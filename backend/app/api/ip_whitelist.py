"""平台访问白名单 API（仅管理员）。"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.ip_whitelist import IpWhitelistStatusOut, IpWhitelistUpdate
from app.services import ip_whitelist, settings_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ip-whitelist", tags=["访问白名单"])


@router.get("", response_model=IpWhitelistStatusOut)
def get_whitelist(
    request: Request,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """读取白名单配置，并返回当前管理员自身 IP 的匹配情况。"""
    current_ip = ip_whitelist.get_client_ip(request)
    return IpWhitelistStatusOut(**ip_whitelist.get_status(db, current_ip))


@router.put("", response_model=IpWhitelistStatusOut)
def update_whitelist(
    payload: IpWhitelistUpdate,
    request: Request,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """保存白名单。启用前校验当前管理员 IP，避免把自己锁在平台之外。"""
    entries, errors = ip_whitelist.parse_entries("\n".join(payload.entries or []))
    if errors:
        raise HTTPException(
            status_code=400,
            detail="以下条目不是合法的 IP 或网段（CIDR）：" + "、".join(errors[:5]),
        )

    current_ip = ip_whitelist.get_client_ip(request)
    if payload.enabled:
        if not entries:
            raise HTTPException(
                status_code=400,
                detail="启用白名单前请至少填写一个允许访问的 IP 或网段，否则所有人都无法访问",
            )
        if not ip_whitelist.is_allowed(current_ip, ip_whitelist.build_networks(entries)) and not payload.force:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"当前访问 IP（{current_ip or '未知'}）不在白名单内，"
                    "保存后你将无法访问平台。请先把该 IP / 网段加入白名单，"
                    "或勾选「仍然保存」"
                ),
            )

    settings_service.set_setting(
        db, settings_service.IP_WHITELIST_ENTRIES_KEY, ip_whitelist.entries_to_text(entries)
    )
    settings_service.set_setting(
        db, settings_service.IP_WHITELIST_ENABLED_KEY, "true" if payload.enabled else "false"
    )
    ip_whitelist.invalidate_cache()
    logger.info(
        "访问白名单已更新：enabled=%s entries=%s operator_ip=%s",
        payload.enabled,
        entries,
        current_ip,
    )
    return IpWhitelistStatusOut(**ip_whitelist.get_status(db, current_ip))


@router.get("/current-ip")
def get_current_ip(request: Request, _: User = Depends(get_current_admin)):
    """仅返回当前来源 IP，便于页面展示与排查代理配置。"""
    ip = ip_whitelist.get_client_ip(request)
    return {"ip": ip, "is_loopback": ip_whitelist.is_loopback(ip)}
