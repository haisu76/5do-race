"""智能导入：把上传文件或网页正文抽取为纯文本。

支持格式：pdf / docx / docm / xlsx / xlsm / csv / txt / md / pptx。
图片（png/jpg 等）需要 OCR，明确提示不支持；旧版 .xls / .doc / .ppt 建议另存为新格式。

网页抓取限制：连接/读取超时 15 秒，正文大小上限 2MB；只允许 http/https 公网地址。
"""
import html as html_lib
import io
import ipaddress
import logging
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import List, Optional
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from openpyxl import load_workbook


logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_URL_BYTES = 2 * 1024 * 1024
MAX_TEXT_CHARS = 20000
URL_TIMEOUT_SECONDS = 15.0
URL_CONNECT_TIMEOUT_SECONDS = 8.0
MIN_TEXT_CHARS = 20

SUPPORTED_EXTENSIONS = (
    ".pdf",
    ".docx",
    ".docm",
    ".txt",
    ".md",
    ".markdown",
    ".csv",
    ".xlsx",
    ".xlsm",
    ".pptx",
)

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".ico")

LEGACY_OFFICE_HINTS = {
    ".doc": ".doc 是旧版 Word 格式，请另存为 .docx 后上传",
    ".xls": ".xls 是旧版 Excel 格式，请另存为 .xlsx 后上传",
    ".ppt": ".ppt 是旧版 PowerPoint 格式，请另存为 .pptx 后上传",
}

URL_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/pdf,text/plain;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# 这些主机名指向本机或内网，抓取时直接拒绝（避免被用来探测内网服务）
BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback"}


@dataclass
class ExtractResult:
    """抽取结果：正文文本 + 来源信息。"""

    text: str
    source_type: str  # file | url
    source_name: str
    source_url: Optional[str] = None
    truncated: bool = False


def _bad_request(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail=message)


def _looks_binary(text: str) -> bool:
    if not text:
        return False
    sample = text[:2000]
    control = sum(1 for ch in sample if ord(ch) < 9 or (13 < ord(ch) < 32) or ord(ch) == 0xFFFD)
    return control / max(len(sample), 1) > 0.05


def decode_text(content: bytes) -> str:
    """按常见中文编码解码，全部失败时用 utf-8 容错解码。"""
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", "ignore")


def _truncated_result(result: ExtractResult) -> ExtractResult:
    """统一截断到模型可接受的正文长度。"""
    if len(result.text) <= MAX_TEXT_CHARS:
        return result
    result.text = result.text[:MAX_TEXT_CHARS]
    result.truncated = True
    return result


def _clean_extracted_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", " ")
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _xml_text(fragment: str, tag: str) -> str:
    """取出 XML 片段里指定标签的文本并反转义。"""
    values = re.findall(rf"<{tag}[^>]*>(.*?)</{tag}>", fragment, re.S)
    return html_lib.unescape("".join(values))


def _extract_docx(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            xml = archive.read("word/document.xml").decode("utf-8", "ignore")
    except (KeyError, zipfile.BadZipFile):
        raise _bad_request("Word 文件解析失败，请确认文件未损坏，或另存为 .docx 后重试")

    paragraphs: List[str] = []
    for chunk in xml.split("</w:p>"):
        line = _xml_text(chunk, "w:t").strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def _extract_pptx(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            slide_names = [
                name
                for name in archive.namelist()
                if re.match(r"ppt/slides/slide\d+\.xml$", name)
            ]
            slide_names.sort(key=lambda name: int(re.findall(r"(\d+)", name)[-1]))
            chunks: List[str] = []
            for name in slide_names:
                xml = archive.read(name).decode("utf-8", "ignore")
                lines = [_xml_text(part, "a:t").strip() for part in xml.split("</a:p>")]
                lines = [line for line in lines if line]
                if lines:
                    chunks.append("\n".join(lines))
    except (KeyError, zipfile.BadZipFile):
        raise _bad_request("PPT 文件解析失败，请确认文件未损坏，或另存为 .pptx 后重试")
    return "\n\n".join(chunks)


def _extract_pdf(content: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:  # 依赖缺失时给出明确提示，而不是 500
        logger.error("pypdf 未安装，无法解析 PDF")
        raise _bad_request("服务端缺少 PDF 解析组件，请联系管理员（缺少 pypdf 依赖）")

    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                raise _bad_request("PDF 已加密，无法读取正文；请取消密码保护后重新上传")
        pages = []
        for page in reader.pages[:60]:
            try:
                pages.append(page.extract_text() or "")
            except Exception:
                continue
    except HTTPException:
        raise
    except Exception:
        raise _bad_request("PDF 解析失败，文件可能已损坏；建议重新导出 PDF 后上传")

    text = "\n".join(pages).strip()
    if len(text) < MIN_TEXT_CHARS:
        raise _bad_request("PDF 中没有可提取的文字（可能是扫描件或纯图片），需要 OCR，当前暂不支持")
    return text


def _extract_xlsx(content: bytes) -> str:
    try:
        workbook = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    except Exception:
        raise _bad_request("Excel 文件解析失败，请确认文件格式正确，或另存为 .xlsx 后重试")

    lines: List[str] = []
    try:
        for sheet in workbook.worksheets:
            sheet_lines: List[str] = []
            for row_idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                if row_idx > 2000:
                    sheet_lines.append("（该工作表行数过多，已截断）")
                    break
                cells = [str(cell).strip() for cell in row if cell is not None and str(cell).strip()]
                if cells:
                    sheet_lines.append(" | ".join(cells))
            if sheet_lines:
                lines.append(f"【工作表：{sheet.title}】\n" + "\n".join(sheet_lines))
    finally:
        workbook.close()
    return "\n\n".join(lines)


def _extract_html(raw_html: str) -> str:
    """去掉脚本/样式，保留标题、meta 描述与正文。"""
    parser = _HtmlTextParser()
    try:
        parser.feed(raw_html)
        parser.close()
    except Exception:
        logger.debug("HTML 解析异常，退化为正则清洗", exc_info=True)

    body = _clean_extracted_text("\n".join(parser.parts))
    header = ""
    title = _clean_extracted_text(parser.title)
    description = _clean_extracted_text(parser.description)
    if title:
        header += title + "\n"
    if description and description not in body:
        header += description + "\n"
    return _clean_extracted_text(header + "\n" + body)


class _HtmlTextParser(HTMLParser):
    """收集可见文本，跳过脚本/样式等非正文节点。"""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "canvas", "template"}
    BLOCK_TAGS = {
        "p", "div", "br", "li", "tr", "td", "th", "section", "article", "header",
        "footer", "table", "ul", "ol", "blockquote", "pre", "hr",
        "h1", "h2", "h3", "h4", "h5", "h6",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []
        self.title: str = ""
        self.description: str = ""
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "meta":
            attr_map = {str(k).lower(): (v or "") for k, v in attrs}
            name = (attr_map.get("name") or attr_map.get("property") or "").lower()
            if name in {"description", "og:description"} and not self.description:
                self.description = attr_map.get("content") or ""
            return
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if tag == "title":
            self._in_title = False
            return
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
            return
        if self._skip_depth:
            return
        if data:
            self.parts.append(data)


def extract_from_upload(filename: str, content: bytes) -> ExtractResult:
    """解析上传文件，返回纯文本。无法识别时抛 HTTPException(400)。"""
    name = (filename or "").strip()
    if not content:
        raise _bad_request("文件内容为空，请重新选择文件")
    if len(content) > MAX_UPLOAD_BYTES:
        raise _bad_request(
            f"文件超过 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB 上限，请压缩或拆分后上传"
        )

    lower = name.lower()
    ext = ("." + lower.rsplit(".", 1)[-1]) if "." in lower else ""

    if ext in IMAGE_EXTENSIONS:
        raise _bad_request("图片需要 OCR 文字识别，当前暂不支持；请上传 PDF / Word / 文本文件，或粘贴包含正文的网址")
    if ext in LEGACY_OFFICE_HINTS:
        raise _bad_request(LEGACY_OFFICE_HINTS[ext])

    if ext == ".pdf":
        text = _extract_pdf(content)
    elif ext in (".docx", ".docm"):
        text = _extract_docx(content)
    elif ext in (".xlsx", ".xlsm"):
        text = _extract_xlsx(content)
    elif ext == ".pptx":
        text = _extract_pptx(content)
    elif ext in (".txt", ".md", ".markdown", ".csv"):
        text = decode_text(content)
        if _looks_binary(text):
            raise _bad_request("文件内容不是纯文本，请确认格式后重新上传")
    elif not ext:
        # 无扩展名时按纯文本尝试，明显是二进制则拒绝
        text = decode_text(content)
        if _looks_binary(text):
            raise _bad_request("无法识别文件格式，请上传 PDF / Word / Excel / 文本文件")
    else:
        raise _bad_request(
            "暂不支持该文件格式，当前可解析：" + "、".join(SUPPORTED_EXTENSIONS)
        )

    cleaned = _clean_extracted_text(text)
    if len(cleaned) < MIN_TEXT_CHARS:
        raise _bad_request("未能从文件中提取到有效正文，请确认文件内容后再试")

    return _truncated_result(
        ExtractResult(text=cleaned, source_type="file", source_name=name or "未命名文件")
    )


def _validate_url(url: str) -> str:
    value = (url or "").strip()
    if not re.match(r"^https?://", value, re.IGNORECASE):
        raise _bad_request("网址必须以 http:// 或 https:// 开头")

    hostname = (urlsplit(value).hostname or "").strip().lower()
    if not hostname:
        raise _bad_request("网址格式不正确，请检查后重试")
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".local"):
        raise _bad_request("不允许抓取本机或内网地址")

    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        return value
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
        raise _bad_request("不允许抓取本机或内网地址")
    return value


def extract_from_url(url: str) -> ExtractResult:
    """抓取网页并抽取正文；失败时抛 HTTPException(400/504) 并说明原因。"""
    target = _validate_url(url)

    try:
        with httpx.Client(
            timeout=httpx.Timeout(URL_TIMEOUT_SECONDS, connect=URL_CONNECT_TIMEOUT_SECONDS),
            follow_redirects=True,
            headers=URL_HEADERS,
        ) as client:
            with client.stream("GET", target) as response:
                if response.status_code >= 400:
                    raise _bad_request(
                        f"网页返回 HTTP {response.status_code}，无法读取正文；"
                        "请确认网址可在浏览器直接打开（可能需要登录或已失效）"
                    )
                content_type = (response.headers.get("content-type") or "").lower()
                final_url = str(response.url)
                buffer = bytearray()
                for chunk in response.iter_bytes():
                    buffer.extend(chunk)
                    if len(buffer) > MAX_URL_BYTES:
                        raise _bad_request(
                            f"网页内容超过 {MAX_URL_BYTES // (1024 * 1024)}MB 上限，已停止抓取；"
                            "建议下载后直接上传文件"
                        )
                content = bytes(buffer)
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail=f"抓取网页超时（{int(URL_TIMEOUT_SECONDS)} 秒），请检查网址是否可访问，或改用上传文件",
        )
    except httpx.HTTPError as exc:
        logger.info("网页抓取失败: %s (%s)", target, type(exc).__name__)
        raise _bad_request("无法访问该网址（网络连接失败），请检查网址或稍后重试")

    if not content:
        raise _bad_request("网页返回内容为空，无法解析；请确认网址可正常访问")

    path = urlsplit(final_url).path.lower()
    if "pdf" in content_type or path.endswith(".pdf"):
        text = _extract_pdf(content)
    elif "image" in content_type:
        raise _bad_request("该网址返回的是图片，需要 OCR 文字识别，当前暂不支持")
    elif "html" in content_type or "xml" in content_type or not content_type:
        text = _extract_html(decode_text(content))
    elif "text/" in content_type or "json" in content_type:
        text = _clean_extracted_text(decode_text(content))
    else:
        raise _bad_request(
            f"该网址返回的内容类型（{content_type.split(';')[0] or '未知'}）暂不支持，"
            "请改用上传文件"
        )

    if len(text) < MIN_TEXT_CHARS:
        raise _bad_request(
            "没有从网页中解析出正文内容：页面可能是纯图片、需要登录，或由脚本动态渲染；"
            "建议改用上传文件"
        )

    return _truncated_result(
        ExtractResult(
            text=text,
            source_type="url",
            source_name=urlsplit(target).hostname or target,
            source_url=target,
        )
    )
