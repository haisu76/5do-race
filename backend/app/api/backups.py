"""数据库备份 API（仅管理员）：配置、记录、立即备份与下载。"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin
from app.db.session import get_db
from app.models.backup_record import BackupRecord
from app.models.user import User
from app.schemas.backup import (
    BackupConfig,
    BackupConfigUpdate,
    BackupRecordListOut,
    BackupRecordOut,
    BackupStatusOut,
)
from app.services import backup_service, settings_service
from app.services.backup_scheduler import backup_scheduler

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/backups", tags=["数据备份"])


def _status(db: Session) -> BackupStatusOut:
    config = settings_service.get_backup_config(db)
    return BackupStatusOut(
        config=BackupConfig(**config),
        scheduler=backup_scheduler.status(),
        storage=backup_service.storage_status(),
    )


@router.get("", response_model=BackupRecordListOut)
def list_backups(
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """最近的备份记录（新→旧）。"""
    total = db.query(BackupRecord).count()
    rows = (
        db.query(BackupRecord)
        .order_by(BackupRecord.id.desc())
        .limit(limit)
        .all()
    )
    return BackupRecordListOut(
        items=[BackupRecordOut(**backup_service.serialize(row)) for row in rows],
        total=total,
    )


@router.get("/config", response_model=BackupStatusOut)
def get_config(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    return _status(db)


@router.put("/config", response_model=BackupStatusOut)
def update_config(
    payload: BackupConfigUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """保存自动备份配置（开关 / 执行时间 / 保留份数），立即重建定时任务。"""
    settings_service.set_setting(
        db, settings_service.BACKUP_ENABLED_KEY, "true" if payload.enabled else "false"
    )
    settings_service.set_setting(db, settings_service.BACKUP_HOUR_KEY, str(payload.hour))
    settings_service.set_setting(db, settings_service.BACKUP_MINUTE_KEY, str(payload.minute))
    settings_service.set_setting(db, settings_service.BACKUP_KEEP_KEY, str(payload.keep))
    backup_scheduler.reload()
    return _status(db)


@router.post("/run", response_model=BackupRecordOut)
def run_backup_now(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """立即执行一次备份（同步返回结果，失败原因也会返回）。"""
    try:
        record = backup_service.create_backup(
            db, trigger="manual", operator=current_user.username
        )
    except backup_service.BackupError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return BackupRecordOut(**backup_service.serialize(record))


@router.get("/{record_id}/download")
def download_backup(
    record_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """下载备份文件（仅成功的备份记录）。"""
    record = db.query(BackupRecord).filter(BackupRecord.id == record_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="备份记录不存在")
    try:
        path = backup_service.get_record_file(record)
    except backup_service.BackupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    media_type = "application/gzip" if path.suffix == ".gz" else "application/octet-stream"
    return FileResponse(path=str(path), filename=path.name, media_type=media_type)
