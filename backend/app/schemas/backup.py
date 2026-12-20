"""数据库备份相关数据模型。"""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class BackupConfig(BaseModel):
    enabled: bool = True
    hour: int = Field(default=3, ge=0, le=23)
    minute: int = Field(default=0, ge=0, le=59)
    keep: int = Field(default=7, ge=1, le=60)


class BackupConfigUpdate(BackupConfig):
    pass


class BackupStatusOut(BaseModel):
    config: BackupConfig
    scheduler: Dict[str, Any] = Field(default_factory=dict)
    storage: Dict[str, Any] = Field(default_factory=dict)


class BackupRecordOut(BaseModel):
    id: int
    filename: Optional[str] = None
    size_bytes: int = 0
    status: str
    trigger: str
    db_type: Optional[str] = None
    operator: Optional[str] = None
    message: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    created_at: Optional[str] = None
    downloadable: bool = False


class BackupRecordListOut(BaseModel):
    items: List[BackupRecordOut] = Field(default_factory=list)
    total: int = 0
