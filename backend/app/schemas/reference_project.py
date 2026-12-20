"""ReferenceProject Pydantic schemas."""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class ReferenceProjectBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    source: Optional[str] = Field(None, max_length=500)
    source_date: Optional[str] = Field(None, max_length=50)
    category: Optional[str] = Field(None, max_length=50)
    tags: List[str] = []


class ReferenceProjectCreate(ReferenceProjectBase):
    pass


class ReferenceProjectUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    source: Optional[str] = None
    source_date: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None


class ReferenceProjectOut(ReferenceProjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_used: bool
    attention_level: int = Field(0, ge=0, le=3, description="关注指数：0 未关注，1-3 星")
    is_favorite: bool = False
    favorited_at: Optional[datetime] = None
    promoted_project_id: Optional[int]
    created_by: Optional[int]
    created_at: datetime
    updated_at: datetime


class AttentionRequest(BaseModel):
    """关注指数设置：0 表示取消关注，1-3 为星级。

    `is_favorite` 保留给旧版前端，true 至少置 1 星，false 清零。
    """
    attention_level: Optional[int] = Field(None, ge=0, le=3)
    is_favorite: Optional[bool] = None


class ReferenceProjectImportItem(BaseModel):
    title: str
    description: Optional[str] = None
    source: Optional[str] = None
    source_date: Optional[str] = None
    category: Optional[str] = None
    tags: List[str] = []


class ReferenceProjectImport(BaseModel):
    items: List[ReferenceProjectImportItem]


class PromoteRequest(BaseModel):
    """Request to promote a reference project to a real project."""
    title: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
