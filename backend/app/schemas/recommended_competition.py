"""RecommendedCompetition Pydantic schemas."""
from datetime import date, datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field, ConfigDict

from app.schemas.competition import CompetitionOut

# 检索时间范围：一个月内 / 半年内 / 一年内 / 自定义起止日期
SearchTimeRange = Literal["one_month", "half_year", "one_year", "custom"]


class RecommendedCompetitionBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    organizer: Optional[str] = Field(None, max_length=200)
    level: Optional[str] = None
    type: Optional[str] = None
    deadline: Optional[str] = None
    description: Optional[str] = None
    official_url: Optional[str] = Field(None, max_length=500)
    source: Optional[str] = Field(None, max_length=100)


class RecommendedCompetitionCreate(RecommendedCompetitionBase):
    audience: Literal["teacher", "student"] = "teacher"
    keyword: Optional[str] = Field(None, max_length=100)


class RecommendedCompetitionUpdate(BaseModel):
    is_read: Optional[bool] = None


class RecommendedCompetitionOut(RecommendedCompetitionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_read: bool
    audience: str = "teacher"
    keyword: Optional[str] = None
    provider: Optional[str] = None
    last_seen_at: Optional[datetime] = None
    is_promoted: bool = False
    competition_id: Optional[int] = None
    # 规则研判结果
    suitability: Optional[str] = None
    track_info: Optional[str] = None
    edition: Optional[str] = None
    edition_year: Optional[int] = None
    audience_fit: Optional[str] = None
    is_past_reference: bool = False
    assessment_basis: Optional[str] = None
    created_at: datetime


class RecommendedPromoteOut(BaseModel):
    """转入正式比赛库的结果：新建的正式比赛 + 更新后的推荐记录。"""

    competition: CompetitionOut
    recommended: RecommendedCompetitionOut


class SearchRequest(BaseModel):
    keyword: str = Field(..., min_length=1, max_length=200)
    audience: Literal["teacher", "student"] = "teacher"
    time_range: Optional[SearchTimeRange] = Field(
        None, description="检索时间范围：one_month / half_year / one_year / custom，不传则不过滤"
    )
    start_date: Optional[date] = Field(None, description="自定义范围的开始日期（time_range=custom 时必填）")
    end_date: Optional[date] = Field(None, description="自定义范围的结束日期（time_range=custom 时必填）")
