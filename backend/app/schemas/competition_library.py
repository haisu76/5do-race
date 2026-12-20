"""备选赛事 Pydantic schemas。"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

# 赛事分类（来源族）→ 展示名，前端筛选下拉与卡片标签都由此返回，避免多处维护
CATEGORY_LABELS = {
    "edu_national": "教育部榜单 · 国家级A类",
    "enterprise": "国内企业 · 平台赛事",
    "international": "国际赛事",
    "industry": "行业 · 专项赛事",
    "pending": "待确认 · 备查",
}

# 查证状态取值（与导入脚本归一化后的值一致）
VERIFY_STATUSES = ("已查证", "待确认", "备查")


class CompetitionLibraryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    category_label: Optional[str] = None
    organizer: Optional[str] = None
    ai_track: Optional[str] = None
    target_audience: Optional[str] = None
    schedule: Optional[str] = None
    awards: Optional[str] = None
    notes: Optional[str] = None
    source_urls: Optional[str] = None
    verify_status: str
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    source_sheet: Optional[str] = None
    source_row: Optional[int] = None
    recommended_id: Optional[int] = None


class LibraryTransferRequest(BaseModel):
    ids: List[int] = Field(..., min_length=1, max_length=200, description="要转入优选赛事的备选赛事记录 ID")


class LibraryTransferedOut(BaseModel):
    id: int
    name: str
    recommended_id: int


class LibraryTransferSkippedOut(BaseModel):
    id: int
    name: str
    reason: str


class LibraryTransferOut(BaseModel):
    transferred: List[LibraryTransferedOut]
    skipped: List[LibraryTransferSkippedOut]


class LibraryOfficialTransferedOut(BaseModel):
    id: int
    name: str
    competition_id: int


class LibraryOfficialTransferOut(BaseModel):
    transferred: List[LibraryOfficialTransferedOut]
    skipped: List[LibraryTransferSkippedOut]


class CompetitionLibraryListOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[CompetitionLibraryOut]


class CategoryCountOut(BaseModel):
    value: str
    label: str
    count: int


class YearCountOut(BaseModel):
    year: int
    count: int


class CompetitionLibraryMetaOut(BaseModel):
    total: int
    categories: List[CategoryCountOut]
    years: List[YearCountOut]
    statuses: List[CategoryCountOut]
    topic_total: int
    source_note: str = Field(..., description="数据口径说明")


class ChallengeTopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seq: Optional[int] = None
    field: Optional[str] = None
    issuer: Optional[str] = None
    title: str
    year: Optional[int] = None


class ChallengeTopicListOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ChallengeTopicOut]


class ChallengeFieldCountOut(BaseModel):
    value: str
    count: int
