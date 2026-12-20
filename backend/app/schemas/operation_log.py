"""操作日志相关数据模型。"""
from typing import List, Optional

from pydantic import BaseModel, Field


class OperationLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    operator: Optional[str] = None
    operator_name: Optional[str] = None
    method: str
    path: str
    module: Optional[str] = None
    action: Optional[str] = None
    status_code: int
    result: str
    ip: Optional[str] = None
    created_at: Optional[str] = None


class OperationLogListOut(BaseModel):
    items: List[OperationLogOut] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20


class OperationLogModuleOut(BaseModel):
    value: str
    label: str
