"""Competition Pydantic schemas."""
from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


COMPETITION_LEVELS = ["国际级", "国家级", "省级", "校级", "其他"]
COMPETITION_TYPES = ["CTF", "对抗赛", "实践赛", "作品赛", "项目", "其他"]
COMPETITION_STATUSES = ["未参赛", "待报名", "已报名", "初赛中", "决赛中", "已完结"]


class CompetitionBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    session: Optional[str] = Field(None, max_length=50)
    organizer: Optional[str] = Field(None, max_length=200)
    host: Optional[str] = Field(None, max_length=200)
    preliminary_date: Optional[date] = None
    final_date: Optional[date] = None
    registration_deadline: Optional[date] = None
    preliminary_format: Optional[str] = Field(None, description="初赛形式，可为空")
    final_format: Optional[str] = Field(None, description="决赛形式，可为空")
    award_setup: Optional[str] = Field(None, description="奖项设置：该比赛设置的奖项、名额与奖励规则，可为空")
    location: Optional[str] = Field(None, max_length=200)
    level: Optional[str] = None
    status: Optional[str] = None
    type: Optional[List[str]] = None
    description: Optional[str] = None
    official_url: Optional[str] = Field(None, max_length=500)
    participants: Optional[str] = Field(None, max_length=500, description="参与人员（多人以逗号分隔）")
    work_name: Optional[str] = Field(None, max_length=200, description="作品名称")
    weight: int = Field(3, ge=1, le=5, description="推荐指数：1-5 星，星级越高越推荐")
    is_independent_track: bool = False
    audience: str = Field("both", description="归属：teacher/student/both")


class CompetitionCreate(CompetitionBase):
    pass


class CompetitionUpdate(BaseModel):
    title: Optional[str] = None
    session: Optional[str] = None
    organizer: Optional[str] = None
    host: Optional[str] = None
    preliminary_date: Optional[date] = None
    final_date: Optional[date] = None
    registration_deadline: Optional[date] = None
    preliminary_format: Optional[str] = None
    final_format: Optional[str] = None
    award_setup: Optional[str] = None
    location: Optional[str] = None
    level: Optional[str] = None
    status: Optional[str] = None
    type: Optional[List[str]] = None
    description: Optional[str] = None
    official_url: Optional[str] = None
    participants: Optional[str] = Field(None, max_length=500)
    work_name: Optional[str] = Field(None, max_length=200)
    weight: Optional[int] = Field(None, ge=1, le=5)
    is_independent_track: Optional[bool] = None
    audience: Optional[str] = None


class CompetitionOut(CompetitionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: Optional[str] = Field(None, description="来源：优选赛事 / 备选赛事 / 手工录入")
    created_by: Optional[int]
    created_at: datetime
    updated_at: datetime


class CompetitionAwardSetupUpdate(BaseModel):
    """奖项设置属于比赛信息，单独开放更新（不校验比赛创建人）。"""

    award_setup: Optional[str] = Field(None, description="奖项设置，传空字符串或 null 表示清空")


class CompetitionImportFailure(BaseModel):
    row: int
    title: Optional[str] = None
    reason: str


class CompetitionImportResult(BaseModel):
    total: int
    success_count: int
    failure_count: int
    created: List[CompetitionOut] = []
    failures: List[CompetitionImportFailure] = []