"""IP / CIDR 访问白名单。

规则保存在 system_settings（ip_whitelist_enabled / ip_whitelist_entries），
由中间件在每个请求上判断是否放行；配置变更后调用 invalidate_cache() 立即生效。

约定：
- 未启用时全部放行；
- 启用后仅白名单内的 IP / 网段可访问，登录接口同样受限；
- 回环地址（127.0.0.0/8、::1）始终放行，作为服务器本机的自救通道
  （可 SSH 登录服务器后用 curl 通过 127.0.0.1 关闭开关）。
"""
import ipaddress
import logging
import re
import threading
import time
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session
from starlette.requests import Request

from app.core.config import settings
from app.services import settings_service

logger = logging.getLogger(__name__)

LOOPBACK_NETWORKS: Tuple[ipaddress._BaseNetwork, ...] = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
)

_SPLIT_PATTERN = re.compile(r"[\s,;，；、]+")

_cache_lock = threading.Lock()
_cache: Dict[str, object] = {"loaded_at": 0.0, "enabled": False, "networks": []}


class WhitelistConfigError(ValueError):
    """白名单配置不合法。"""


def parse_entries(raw: Optional[str]) -> Tuple[List[str], List[str]]:
    """解析 IP / CIDR 文本，返回 (规范化后的合法条目, 非法条目)。"""
    entries: List[str] = []
    errors: List[str] = []
    for part in _SPLIT_PATTERN.split(raw or ""):
        text = part.strip()
        if not text or text.startswith("#"):
            continue
        try:
            network = ipaddress.ip_network(text, strict=False)
        except ValueError:
            errors.append(text)
            continue
        normalized = str(network)
        if normalized not in entries:
            entries.append(normalized)
    return entries, errors


def entries_to_text(entries: List[str]) -> str:
    return "\n".join(entries)


def build_networks(entries: List[str]) -> List[ipaddress._BaseNetwork]:
    networks: List[ipaddress._BaseNetwork] = []
    for entry in entries:
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            logger.warning("忽略非法的白名单条目：%s", entry)
    return networks


def normalize_ip(raw: Optional[str]) -> str:
    """去掉端口、IPv6 方括号与 IPv4-mapped 前缀，返回可用于匹配的 IP 文本。"""
    text = (raw or "").strip()
    if not text:
        return ""
    if text.startswith("[") and "]" in text:
        text = text[1 : text.index("]")]
    if text.count(":") == 1 and "." in text:  # 1.2.3.4:5678
        text = text.split(":")[0]
    if text.lower().startswith("::ffff:") and "." in text:
        text = text[7:]
    return text


def get_client_ip(request: Request) -> str:
    """取真实来源 IP。

    平台部署在 nginx 之后：nginx 会用 $remote_addr 覆盖 X-Real-IP，
    因此优先采信 X-Real-IP；其次取 X-Forwarded-For 的最后一跳（由可信代理追加），
    最后回落到直连地址。这样可以避免客户端伪造 X-Forwarded-For 绕过白名单。
    """
    if settings.TRUST_PROXY_HEADERS:
        real_ip = normalize_ip(request.headers.get("x-real-ip"))
        if real_ip:
            return real_ip
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            ip = normalize_ip(forwarded.split(",")[-1])
            if ip:
                return ip
    client = request.client
    return normalize_ip(client.host if client else "")


def is_allowed(ip: str, networks: List[ipaddress._BaseNetwork]) -> bool:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if any(address in loopback for loopback in LOOPBACK_NETWORKS):
        return True
    return any(address in network for network in networks)


def is_loopback(ip: str) -> bool:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(address in loopback for loopback in LOOPBACK_NETWORKS)


def load_rules(db: Session) -> Tuple[bool, List[str], List[ipaddress._BaseNetwork]]:
    enabled = settings_service.get_bool_setting(db, settings_service.IP_WHITELIST_ENABLED_KEY, False)
    raw = settings_service.get_setting(db, settings_service.IP_WHITELIST_ENTRIES_KEY) or ""
    entries, _errors = parse_entries(raw)
    return enabled, entries, build_networks(entries)


def invalidate_cache() -> None:
    with _cache_lock:
        _cache["loaded_at"] = 0.0


def get_cached_rules() -> Tuple[bool, List[ipaddress._BaseNetwork]]:
    """带短 TTL 缓存的规则读取，避免每个请求都查一次库。"""
    now = time.monotonic()
    with _cache_lock:
        loaded_at = float(_cache.get("loaded_at") or 0.0)
        if loaded_at and now - loaded_at < max(0.0, settings.IP_WHITELIST_CACHE_SECONDS):
            return bool(_cache["enabled"]), list(_cache["networks"])  # type: ignore[arg-type]

    from app.db.session import SessionLocal  # 延迟导入，避免循环依赖

    db = SessionLocal()
    try:
        enabled, _entries, networks = load_rules(db)
    except Exception:  # 数据库不可用时不应直接锁死平台
        logger.exception("读取白名单配置失败，本次请求按放行处理")
        return False, []
    finally:
        db.close()

    with _cache_lock:
        _cache["loaded_at"] = now
        _cache["enabled"] = enabled
        _cache["networks"] = networks
    return enabled, networks


def get_status(db: Session, current_ip: str) -> dict:
    enabled, entries, networks = load_rules(db)
    current_allowed = is_allowed(current_ip, networks) if enabled else True
    return {
        "enabled": enabled,
        "entries": entries,
        "entries_text": entries_to_text(entries),
        "current_ip": current_ip,
        "current_ip_allowed": current_allowed,
        "current_ip_is_loopback": is_loopback(current_ip),
        "trust_proxy_headers": settings.TRUST_PROXY_HEADERS,
    }
