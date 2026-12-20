"""System Setting API routes - manage system configuration."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin
from app.db.session import get_db
from app.models.user import User
from app.models.setting import SystemSetting
from app.schemas.setting import SettingUpdate, SettingsMapOut
from app.services import settings_service
from app.services.auto_search_scheduler import auto_search_scheduler


router = APIRouter(prefix="/settings", tags=["系统设置"])


@router.get("", response_model=SettingsMapOut)
def get_settings(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Get all system settings as a key-value map（密钥类配置不下发明文）。"""
    rows = db.query(SystemSetting).all()
    return SettingsMapOut(
        settings={
            r.key: r.value
            for r in rows
            if r.key not in settings_service.SECRET_SETTING_KEYS
        }
    )


@router.put("", response_model=SettingsMapOut)
def update_settings(
    payload: SettingUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Update a single setting (upsert by key)."""
    settings_service.set_setting(db, payload.key, payload.value)

    # 自动搜索的启用状态/频率变更后立即重建定时任务
    if payload.key in settings_service.SCHEDULER_SETTING_KEYS:
        auto_search_scheduler.reload()

    # 返回全部（过滤密钥类配置）
    rows = db.query(SystemSetting).all()
    return SettingsMapOut(
        settings={
            r.key: r.value
            for r in rows
            if r.key not in settings_service.SECRET_SETTING_KEYS
        }
    )