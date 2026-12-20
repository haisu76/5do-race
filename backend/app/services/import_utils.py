"""批量导入公共工具：xlsx / csv 读取、表头列匹配、日期与多值解析。

解析方式与「学生档案」批量导入保持一致：第一行为表头，行号从 2 开始，
整行空值跳过；表头按别名匹配，缺少必填列时直接报 400。
"""
import csv
import io
import json
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from fastapi import HTTPException
from openpyxl import load_workbook


DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日", "%Y%m%d")
MULTI_VALUE_SPLIT = re.compile(r"[、,，;；/\s]+")


def cell_text(value: Any) -> str:
    """把单元格值转成去空白文本；整数值的浮点数不带 .0，日期转为 ISO 文本。"""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def parse_import_rows(filename: str, content: bytes) -> Tuple[List[str], List[Tuple[int, List[str]]]]:
    """解析上传文件，返回 (表头, [(行号, 各列文本)])。行号从 2 开始（第 1 行为表头）。"""
    name = (filename or "").lower()
    if name.endswith(".csv"):
        text = None
        for encoding in ("utf-8-sig", "gb18030", "utf-8"):
            try:
                text = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise HTTPException(status_code=400, detail="CSV 文件编码无法识别，请使用 UTF-8 或 GBK 编码")
        rows = [row for row in csv.reader(io.StringIO(text)) if any((c or "").strip() for c in row)]
        if not rows:
            raise HTTPException(status_code=400, detail="文件内容为空")
        header = [cell_text(c) for c in rows[0]]
        return header, [(idx, [cell_text(c) for c in row]) for idx, row in enumerate(rows[1:], start=2)]

    if name.endswith((".xlsx", ".xlsm")):
        try:
            workbook = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        except Exception:
            raise HTTPException(status_code=400, detail="Excel 文件解析失败，请确认文件格式正确")
        sheet = workbook.active
        parsed: List[Tuple[int, List[str]]] = []
        header: List[str] = []
        for row_idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = [cell_text(c) for c in row]
            if row_idx == 1:
                header = cells
                continue
            if not any(cells):
                continue
            parsed.append((row_idx, cells))
        workbook.close()
        if not header:
            raise HTTPException(status_code=400, detail="文件内容为空")
        return header, parsed

    raise HTTPException(status_code=400, detail="仅支持 .xlsx 或 .csv 文件")


def map_columns(
    header: Sequence[str],
    aliases: Dict[str, Sequence[str]],
    required: Sequence[str],
    labels: Dict[str, str],
    template_headers: Sequence[str],
) -> Dict[str, int]:
    """按表头别名定位列下标；缺少必填列时报 400 并列出模板表头。"""
    col_map: Dict[str, int] = {}
    for idx, cell in enumerate(header):
        text = (cell or "").strip()
        if not text:
            continue
        for field, names in aliases.items():
            if field not in col_map and text in names:
                col_map[field] = idx
                break
    for field in required:
        if field not in col_map:
            raise HTTPException(
                status_code=400,
                detail=f"导入文件缺少「{labels[field]}」列，表头需包含：" + "、".join(template_headers),
            )
    return col_map


def row_values(cells: Sequence[str], col_map: Dict[str, int]) -> Dict[str, str]:
    return {field: (cells[col] if col < len(cells) else "") for field, col in col_map.items()}


def is_blank_row(values: Dict[str, str]) -> bool:
    return not any((v or "").strip() for v in values.values())


def parse_date_text(text: str, label: str) -> Optional[date]:
    """解析日期文本；空值返回 None，无法识别抛 ValueError。"""
    value = (text or "").strip()
    if not value:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"{label}格式无法识别（示例：2025-03-01）")


def split_multi_values(text: str) -> List[str]:
    """把「CTF、对抗赛」这类多值文本拆成列表；支持 JSON 数组文本。"""
    value = (text or "").strip()
    if not value:
        return []
    if value.startswith("["):
        try:
            loaded = json.loads(value)
        except ValueError:
            loaded = None
        if isinstance(loaded, list):
            return [str(item).strip() for item in loaded if str(item).strip()]
    return [part.strip() for part in MULTI_VALUE_SPLIT.split(value) if part.strip()]


def parse_int_text(text: str, label: str) -> Optional[int]:
    """解析整数文本；空值返回 None，无法识别抛 ValueError。"""
    value = (text or "").strip()
    if not value:
        return None
    try:
        number = float(value)
    except ValueError:
        raise ValueError(f"{label}需为整数")
    if not number.is_integer():
        raise ValueError(f"{label}需为整数")
    return int(number)
