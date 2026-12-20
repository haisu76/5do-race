"""System setting helpers: typed access, keyword parsing and default seeding."""
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.models.setting import SystemSetting


SEARCH_KEYWORD_KEY = "search_keyword"
AUTO_SEARCH_ENABLED_KEY = "auto_search_enabled"
AUTO_SEARCH_FREQUENCY_KEY = "auto_search_frequency"
AUTO_SEARCH_TEACHER_KEYWORDS_KEY = "auto_search_teacher_keywords"
AUTO_SEARCH_STUDENT_KEYWORDS_KEY = "auto_search_student_keywords"

# 智能导入（DeepSeek）配置
DEEPSEEK_ENABLED_KEY = "deepseek_enabled"
DEEPSEEK_BASE_URL_KEY = "deepseek_base_url"
DEEPSEEK_MODEL_KEY = "deepseek_model"
DEEPSEEK_API_KEY_KEY = "deepseek_api_key"
DEEPSEEK_DEFAULT_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_DEFAULT_MODEL = "deepseek-chat"

# 平台访问白名单配置
IP_WHITELIST_ENABLED_KEY = "ip_whitelist_enabled"
IP_WHITELIST_ENTRIES_KEY = "ip_whitelist_entries"

# 数据自动备份配置
BACKUP_ENABLED_KEY = "backup_enabled"
BACKUP_HOUR_KEY = "backup_hour"
BACKUP_MINUTE_KEY = "backup_minute"
BACKUP_KEEP_KEY = "backup_keep"
DEFAULT_BACKUP_KEEP = 7

# 需要脱敏的配置项：列表接口不返回明文
SECRET_SETTING_KEYS = {DEEPSEEK_API_KEY_KEY}


FREQUENCIES = ("realtime", "daily", "weekly")
AUDIENCES = ("teacher", "student")

# 影响调度计划、变更后需要重新加载定时任务的配置键
SCHEDULER_SETTING_KEYS = {AUTO_SEARCH_ENABLED_KEY, AUTO_SEARCH_FREQUENCY_KEY}

# 默认设置项：(默认值, 说明)。服务启动时补齐缺失项，便于系统设置页直接展示。
DEFAULT_SETTINGS = {
    SEARCH_KEYWORD_KEY: (
        app_settings.AUTO_SEARCH_DEFAULT_TEACHER_KEYWORDS,
        "优选赛事搜索关键词（教师相关比赛），多个关键词用逗号分隔",
    ),
    AUTO_SEARCH_ENABLED_KEY: (
        "true" if app_settings.AUTO_SEARCH_ENABLED else "false",
        "是否启用优选赛事定时检索 true/false",
    ),
    AUTO_SEARCH_FREQUENCY_KEY: (
        app_settings.AUTO_SEARCH_FREQUENCY
        if app_settings.AUTO_SEARCH_FREQUENCY in FREQUENCIES
        else "daily",
        "优选赛事检索频率：realtime（实时轮询）/ daily（每天）/ weekly（每周）",
    ),
    AUTO_SEARCH_TEACHER_KEYWORDS_KEY: (
        "",
        "优选赛事-教师比赛关键词，多个用逗号分隔；留空则沿用 search_keyword",
    ),
    AUTO_SEARCH_STUDENT_KEYWORDS_KEY: (
        app_settings.AUTO_SEARCH_DEFAULT_STUDENT_KEYWORDS,
        "优选赛事-学生比赛关键词，多个用逗号分隔",
    ),
    DEEPSEEK_ENABLED_KEY: (
        "false",
        "是否启用 DeepSeek 智能导入（上传文件/网址自动结构化）true/false",
    ),
    DEEPSEEK_BASE_URL_KEY: (
        DEEPSEEK_DEFAULT_BASE_URL,
        "DeepSeek OpenAI 兼容接口地址，默认 https://api.deepseek.com",
    ),
    DEEPSEEK_MODEL_KEY: (
        DEEPSEEK_DEFAULT_MODEL,
        "DeepSeek 模型名称，默认 deepseek-chat",
    ),
    DEEPSEEK_API_KEY_KEY: (
        "",
        "DeepSeek API Key（仅管理员可读写，接口返回时脱敏）",
    ),
    IP_WHITELIST_ENABLED_KEY: (
        "false",
        "是否启用平台访问白名单 true/false；未启用时所有 IP 均可访问",
    ),
    IP_WHITELIST_ENTRIES_KEY: (
        "",
        "允许访问的 IP / 网段（CIDR），每行一个；留空表示全部拒绝（回环地址除外）",
    ),
    BACKUP_ENABLED_KEY: (
        "true",
        "是否启用数据库自动备份 true/false",
    ),
    BACKUP_HOUR_KEY: (
        "3",
        "自动备份执行小时（0-23，按平台时区）",
    ),
    BACKUP_MINUTE_KEY: (
        "0",
        "自动备份执行分钟（0-59）",
    ),
    BACKUP_KEEP_KEY: (
        "7",
        "备份保留份数，超出后自动删除最旧备份",
    ),
}

LAST_RUN_SETTING_KEYS = {
    "teacher": "auto_search_teacher_last_run_at",
    "student": "auto_search_student_last_run_at",
}

# 默认值调整时，把仍是旧默认值的记录升级为新默认值（用户自定义值不受影响）
LEGACY_DEFAULT_VALUES = {
    AUTO_SEARCH_STUDENT_KEYWORDS_KEY: (
        "人工智能,网络安全,物联网",
        app_settings.AUTO_SEARCH_DEFAULT_STUDENT_KEYWORDS,
    ),
}


def ensure_default_settings(db: Session) -> None:
    """Insert default settings that do not exist yet, and upgrade legacy defaults."""
    rows = {row.key: row for row in db.query(SystemSetting).all()}
    changed = False

    for key, (value, description) in DEFAULT_SETTINGS.items():
        row = rows.get(key)
        if row is None:
            db.add(SystemSetting(key=key, value=value, description=description))
            changed = True
            continue
        legacy = LEGACY_DEFAULT_VALUES.get(key)
        if legacy and (row.value or "") == legacy[0]:
            row.value = legacy[1]
            changed = True

    if changed:
        db.commit()


def get_setting(db: Session, key: str, default: Optional[str] = None) -> Optional[str]:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row is None or row.value is None:
        return default
    return row.value


def set_setting(db: Session, key: str, value: Optional[str]) -> SystemSetting:
    """Upsert a setting; missing description is filled from DEFAULT_SETTINGS."""
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row:
        row.value = value
    else:
        row = SystemSetting(key=key, value=value)
        db.add(row)
    default = DEFAULT_SETTINGS.get(key)
    if default and not row.description:
        row.description = default[1]
    db.commit()
    db.refresh(row)
    return row


def get_bool_setting(db: Session, key: str, default: bool = False) -> bool:
    raw = get_setting(db, key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "启用"}


def get_int_setting(db: Session, key: str, default: int, minimum: int, maximum: int) -> int:
    raw = get_setting(db, key)
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, value))


def get_backup_config(db: Session) -> dict:
    """自动备份配置（数据库设置优先，非法值回落默认）。"""
    return {
        "enabled": get_bool_setting(db, BACKUP_ENABLED_KEY, True),
        "hour": get_int_setting(db, BACKUP_HOUR_KEY, 3, 0, 23),
        "minute": get_int_setting(db, BACKUP_MINUTE_KEY, 0, 0, 59),
        "keep": get_int_setting(db, BACKUP_KEEP_KEY, DEFAULT_BACKUP_KEEP, 1, 60),
    }


def mask_secret(value: Optional[str]) -> str:
    """密钥脱敏展示：只保留前 3 位与后 4 位，绝不返回明文。"""
    secret = (value or "").strip()
    if not secret:
        return ""
    if len(secret) <= 8:
        return "****"
    return f"{secret[:3]}****{secret[-4:]}"



def parse_keywords(raw: Optional[str]) -> List[str]:
    """Split a comma/semicolon/newline separated string into unique keywords."""
    if not raw:
        return []
    normalized = raw.replace("，", ",").replace("；", ";").replace("、", ",").replace("\n", ",")
    result: List[str] = []
    seen = set()
    for part in normalized.replace(";", ",").split(","):
        keyword = part.strip()
        if not keyword or keyword in seen:
            continue
        seen.add(keyword)
        result.append(keyword)
    return result[: app_settings.AUTO_SEARCH_MAX_KEYWORDS]


def get_auto_search_enabled(db: Session) -> bool:
    return get_bool_setting(db, AUTO_SEARCH_ENABLED_KEY, app_settings.AUTO_SEARCH_ENABLED)


def get_auto_search_frequency(db: Session) -> str:
    raw = (get_setting(db, AUTO_SEARCH_FREQUENCY_KEY) or app_settings.AUTO_SEARCH_FREQUENCY).strip().lower()
    return raw if raw in FREQUENCIES else "daily"


def get_auto_search_keywords(db: Session, audience: str) -> List[str]:
    """Resolve keywords for an audience.

    Teacher keywords: auto_search_teacher_keywords -> search_keyword -> env default.
    Student keywords: auto_search_student_keywords -> env default.
    """
    if audience == "student":
        return parse_keywords(
            get_setting(db, AUTO_SEARCH_STUDENT_KEYWORDS_KEY) or app_settings.AUTO_SEARCH_DEFAULT_STUDENT_KEYWORDS
        )

    keywords = parse_keywords(get_setting(db, AUTO_SEARCH_TEACHER_KEYWORDS_KEY))
    if keywords:
        return keywords
    keywords = parse_keywords(get_setting(db, SEARCH_KEYWORD_KEY))
    if keywords:
        return keywords
    return parse_keywords(app_settings.AUTO_SEARCH_DEFAULT_TEACHER_KEYWORDS)


def get_raw_auto_search_keywords(db: Session, audience: str) -> str:
    """Raw (unresolved) setting value, used by the config API to show what was saved."""
    key = AUTO_SEARCH_STUDENT_KEYWORDS_KEY if audience == "student" else AUTO_SEARCH_TEACHER_KEYWORDS_KEY
    return get_setting(db, key) or ""
