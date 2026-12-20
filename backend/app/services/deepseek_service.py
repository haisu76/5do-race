"""DeepSeek 智能导入服务：配置读写、脱敏展示与结构化抽取。

配置保存在 system_settings 表（仅管理员可写），API Key 只在本模块读取，
不会出现在任何返回体、日志或前端 bundle 中。
"""
import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services import settings_service
from app.services.document_extract import ExtractResult


logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 90.0
MAX_TAGS = 8
MAX_TITLE_CHARS = 60
MAX_SUMMARY_CHARS = 160
MAX_DESCRIPTION_CHARS = 2000

TARGET_LABELS = {"project": "建设项目", "reference": "参考项目"}
TARGETS = tuple(TARGET_LABELS)

SYSTEM_PROMPT = """你是高校竞赛项目管理平台的信息抽取助手。请阅读用户提供的资料，整理成结构化项目信息。

只输出一个 JSON 对象，不要输出任何解释、前言或 Markdown 代码块。JSON 字段如下：
- title：项目名称，简洁准确，不超过 60 字
- summary：一句话简介，不超过 120 字
- description：项目详细描述，包含背景、方案、技术实现与成果，不超过 1200 字
- competition_name：资料涉及的赛事名称；没有就填空字符串
- year：年份，4 位数字字符串（如 "2024"）；没有就填空字符串
- team：团队或队伍名称；没有就填空字符串
- leader：负责人或指导教师；没有就填空字符串
- tech_points：技术点数组，最多 8 个短语
- tags：标签数组，最多 8 个短语
- category：单个分类词，如 AI、Web、嵌入式、机器人；判断不出就填空字符串

要求：
1. 只依据资料内容抽取，严禁编造资料中没有的信息；缺失字段用空字符串或空数组。
2. 保持资料原文语言（中文资料输出中文）。
3. 输出必须是合法 JSON，不要包含注释、尾随逗号或代码块标记。"""


class DeepSeekNotConfigured(RuntimeError):
    """未配置 API Key 或功能未启用。"""


class DeepSeekError(RuntimeError):
    """调用 DeepSeek 失败，message 可直接展示给用户。"""


@dataclass
class DeepSeekConfig:
    enabled: bool
    base_url: str
    model: str
    api_key: str

    @property
    def ready(self) -> bool:
        return bool(self.enabled and self.api_key)


def load_config(db: Session) -> DeepSeekConfig:
    base_url = (
        settings_service.get_setting(db, settings_service.DEEPSEEK_BASE_URL_KEY)
        or settings_service.DEEPSEEK_DEFAULT_BASE_URL
    ).strip()
    model = (
        settings_service.get_setting(db, settings_service.DEEPSEEK_MODEL_KEY)
        or settings_service.DEEPSEEK_DEFAULT_MODEL
    ).strip()
    api_key = (settings_service.get_setting(db, settings_service.DEEPSEEK_API_KEY_KEY) or "").strip()
    return DeepSeekConfig(
        enabled=settings_service.get_bool_setting(db, settings_service.DEEPSEEK_ENABLED_KEY, False),
        base_url=base_url.rstrip("/") or settings_service.DEEPSEEK_DEFAULT_BASE_URL,
        model=model or settings_service.DEEPSEEK_DEFAULT_MODEL,
        api_key=api_key,
    )


def public_config(db: Session) -> Dict[str, Any]:
    """管理端配置视图：只返回脱敏后的密钥。"""
    config = load_config(db)
    return {
        "enabled": config.enabled,
        "base_url": config.base_url,
        "model": config.model,
        "api_key_set": bool(config.api_key),
        "api_key_masked": settings_service.mask_secret(config.api_key),
    }


def status(db: Session) -> Dict[str, Any]:
    """任意登录用户可读的可用性状态（不含密钥）。"""
    config = load_config(db)
    if not config.api_key:
        message = "智能导入尚未配置：请联系管理员在「系统设置 → DeepSeek 智能导入」中填写 API Key 并启用"
    elif not config.enabled:
        message = "智能导入已停用：请联系管理员在「系统设置 → DeepSeek 智能导入」中开启"
    else:
        message = ""
    return {
        "enabled": config.enabled,
        "configured": bool(config.api_key),
        "ready": config.ready,
        "model": config.model,
        "message": message,
    }


def save_config(
    db: Session,
    enabled: bool,
    base_url: str,
    model: str,
    api_key: Optional[str] = None,
    clear_api_key: bool = False,
) -> Dict[str, Any]:
    """保存配置；api_key 为空表示保持不变，clear_api_key=True 表示清空。"""
    normalized_base = (base_url or "").strip().rstrip("/")
    if not normalized_base:
        normalized_base = settings_service.DEEPSEEK_DEFAULT_BASE_URL
    if not re.match(r"^https?://", normalized_base, re.IGNORECASE):
        raise HTTPException(status_code=400, detail="接口地址必须以 http:// 或 https:// 开头")

    normalized_model = (model or "").strip()
    if not normalized_model:
        raise HTTPException(status_code=400, detail="请填写模型名称（默认 deepseek-chat）")

    settings_service.set_setting(
        db, settings_service.DEEPSEEK_ENABLED_KEY, "true" if enabled else "false"
    )
    settings_service.set_setting(db, settings_service.DEEPSEEK_BASE_URL_KEY, normalized_base)
    settings_service.set_setting(db, settings_service.DEEPSEEK_MODEL_KEY, normalized_model)

    new_key = (api_key or "").strip()
    if clear_api_key:
        settings_service.set_setting(db, settings_service.DEEPSEEK_API_KEY_KEY, "")
    elif new_key:
        settings_service.set_setting(db, settings_service.DEEPSEEK_API_KEY_KEY, new_key)
    return public_config(db)


def ensure_ready(config: DeepSeekConfig) -> None:
    if not config.api_key:
        raise DeepSeekNotConfigured(
            "智能导入尚未配置：请联系管理员在「系统设置 → DeepSeek 智能导入」中填写 API Key 并启用"
        )
    if not config.enabled:
        raise DeepSeekNotConfigured(
            "智能导入已停用：请联系管理员在「系统设置 → DeepSeek 智能导入」中开启"
        )


def _endpoint(base_url: str) -> str:
    base = (base_url or settings_service.DEEPSEEK_DEFAULT_BASE_URL).strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def _extract_json_object(content: str) -> Dict[str, Any]:
    text = (content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except ValueError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise DeepSeekError("DeepSeek 返回的内容不是有效 JSON，请重试")
        try:
            parsed = json.loads(text[start : end + 1])
        except ValueError:
            raise DeepSeekError("DeepSeek 返回的内容不是有效 JSON，请重试")
    if not isinstance(parsed, dict):
        raise DeepSeekError("DeepSeek 返回的结构不符合预期，请重试")
    return parsed


def _error_detail(response: httpx.Response) -> str:
    """取上游错误信息用于提示（不含密钥）。"""
    try:
        data = response.json()
        message = str((data or {}).get("error", {}).get("message") or "")
    except ValueError:
        message = ""
    if not message:
        message = (response.text or "")[:200]
    return re.sub(r"\s+", " ", message).strip()


def call_deepseek(config: DeepSeekConfig, text: str, target: str, source_hint: str) -> Dict[str, Any]:
    """调用 DeepSeek 抽取结构化字段，返回原始 dict。"""
    ensure_ready(config)

    user_prompt = (
        f"目标库：{TARGET_LABELS.get(target, target)}\n"
        f"资料名称：{source_hint or '未命名资料'}\n"
        f"资料正文：\n{text}"
    )
    payload = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 2000,
        "stream": False,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = client.post(_endpoint(config.base_url), json=payload, headers=headers)
    except httpx.TimeoutException:
        raise DeepSeekError(
            f"调用 DeepSeek 超时（{int(REQUEST_TIMEOUT_SECONDS)} 秒），请稍后重试或改用更短的资料"
        )
    except httpx.HTTPError as exc:
        logger.warning("DeepSeek 请求失败: %s", type(exc).__name__)
        raise DeepSeekError("无法连接 DeepSeek 服务，请检查接口地址与服务器网络后重试")

    if response.status_code == 401:
        raise DeepSeekError("DeepSeek 鉴权失败：API Key 无效或已过期，请在系统设置中更新")
    if response.status_code == 402:
        raise DeepSeekError("DeepSeek 账户余额不足，请充值后重试")
    if response.status_code == 429:
        raise DeepSeekError("DeepSeek 请求过于频繁（限流），请稍后重试")
    if response.status_code >= 500:
        raise DeepSeekError(f"DeepSeek 服务暂时不可用（HTTP {response.status_code}），请稍后重试")
    if response.status_code >= 400:
        detail = _error_detail(response)
        raise DeepSeekError(
            f"DeepSeek 拒绝了请求（HTTP {response.status_code}）" + (f"：{detail}" if detail else "")
        )

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise DeepSeekError("DeepSeek 返回内容为空或格式异常，请重试")

    return _extract_json_object(content)


def _as_text(value: Any, limit: int = 0) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        text = "、".join(str(item).strip() for item in value if str(item).strip())
    else:
        text = str(value)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit]
    return text


def _as_list(value: Any, limit: int = MAX_TAGS) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = re.split(r"[、,，;；/\n]+", value)
    elif isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        return []
    result: List[str] = []
    for item in items:
        text = re.sub(r"\s+", " ", item).strip().strip("#")
        if not text or text in result:
            continue
        result.append(text[:40])
        if len(result) >= limit:
            break
    return result


def _normalize_year(value: Any) -> str:
    match = re.search(r"(19|20)\d{2}", _as_text(value))
    return match.group(0) if match else ""


def normalize_raw(raw: Dict[str, Any]) -> Dict[str, Any]:
    """把模型输出收敛到稳定的字段结构。"""
    return {
        "title": _as_text(raw.get("title"), MAX_TITLE_CHARS),
        "summary": _as_text(raw.get("summary"), MAX_SUMMARY_CHARS),
        "description": _as_text(raw.get("description"), MAX_DESCRIPTION_CHARS),
        "competition_name": _as_text(raw.get("competition_name"), 200),
        "year": _normalize_year(raw.get("year")),
        "team": _as_text(raw.get("team"), 120),
        "leader": _as_text(raw.get("leader"), 120),
        "tech_points": _as_list(raw.get("tech_points")),
        "tags": _as_list(raw.get("tags")),
        "category": _as_text(raw.get("category"), 20),
    }


def _merge_tags(tags: List[str], tech_points: List[str]) -> List[str]:
    merged: List[str] = []
    for item in list(tags) + list(tech_points):
        if item and item not in merged:
            merged.append(item)
        if len(merged) >= MAX_TAGS:
            break
    return merged


def _compose_description(raw: Dict[str, Any], include_summary: bool) -> str:
    blocks: List[str] = []
    if include_summary and raw["summary"]:
        blocks.append(raw["summary"])
    if raw["description"] and raw["description"] != raw["summary"]:
        blocks.append(raw["description"])
    if raw["tech_points"]:
        blocks.append("技术点：" + "、".join(raw["tech_points"]))
    facts: List[str] = []
    if raw["competition_name"]:
        facts.append("赛事：" + raw["competition_name"])
    if raw["year"]:
        facts.append("年份：" + raw["year"])
    if raw["team"]:
        facts.append("团队：" + raw["team"])
    if raw["leader"]:
        facts.append("负责人：" + raw["leader"])
    if facts:
        blocks.append("；".join(facts))
    return "\n\n".join(blocks)


def build_preview(
    raw: Dict[str, Any],
    target: str,
    extracted: ExtractResult,
) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
    """把模型输出映射为目标库可编辑字段，并给出提示。"""
    tags = _merge_tags(raw["tags"], raw["tech_points"])
    warnings: List[str] = []
    if not raw["title"]:
        warnings.append("未识别出项目名称，请在预览中手动填写")
    if not raw["summary"] and not raw["description"]:
        warnings.append("未识别出项目简介，请在预览中手动补充")

    if target == "project":
        fields = {
            "title": raw["title"],
            "summary": raw["summary"],
            "description": _compose_description(raw, include_summary=False),
            "category": raw["category"] or None,
            "tags": tags,
            "status": "迭代中",
            "source": "独立创建",
        }
    else:
        fields = {
            "title": raw["title"],
            "description": _compose_description(raw, include_summary=True),
            "source": raw["competition_name"] or extracted.source_name,
            "source_date": raw["year"] or None,
            "category": raw["category"] or None,
            "tags": tags,
        }

    meta = {
        "competition_name": raw["competition_name"],
        "year": raw["year"],
        "team": raw["team"],
        "leader": raw["leader"],
        "tech_points": raw["tech_points"],
    }
    return fields, meta, warnings


def extract_preview(
    db: Session, text: str, target: str, extracted: ExtractResult
) -> Dict[str, Any]:
    """完整链路：校验配置 -> 调用模型 -> 映射字段（不写库）。"""
    config = load_config(db)
    ensure_ready(config)
    source_hint = extracted.source_name or extracted.source_url or "未命名资料"
    raw = normalize_raw(call_deepseek(config, text, target, source_hint))
    fields, meta, warnings = build_preview(raw, target, extracted)
    if extracted.truncated:
        warnings.append("资料正文较长，仅解析了前 20000 字")
    return {
        "target": target,
        "source_type": extracted.source_type,
        "source_name": extracted.source_name,
        "source_url": extracted.source_url,
        "text_length": len(text),
        "text_preview": text[:200],
        "fields": fields,
        "meta": meta,
        "warnings": warnings,
    }
