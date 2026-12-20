"""Auto search Pydantic schemas."""
from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.recommended_competition import SearchTimeRange


Frequency = Literal["realtime", "daily", "weekly"]
Audience = Literal["teacher", "student"]


class AutoSearchConfigOut(BaseModel):
    enabled: bool
    frequency: Frequency
    teacher_keywords: List[str]
    student_keywords: List[str]
    teacher_keywords_raw: str = ""
    student_keywords_raw: str = ""
    search_keyword: str = ""
    provider: str
    provider_label: str
    provider_configured: bool
    provider_missing: List[str] = Field(default_factory=list)
    max_keywords: int
    timezone: str
    realtime_interval_minutes: int
    daily_hour: int
    weekly_day_of_week: str
    last_teacher_run_at: Optional[str] = None
    last_student_run_at: Optional[str] = None


class AutoSearchConfigUpdate(BaseModel):
    enabled: Optional[bool] = None
    frequency: Optional[Frequency] = None
    teacher_keywords: Optional[List[str]] = None
    student_keywords: Optional[List[str]] = None


class AutoSearchRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    audience: str
    trigger: str
    frequency: Optional[str] = None
    provider: Optional[str] = None
    keywords: Optional[str] = None
    status: str
    total_found: int = 0
    total_saved: int = 0
    total_duplicated: int = 0
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class AutoSearchRunRequest(BaseModel):
    audience: Literal["teacher", "student", "both"] = "teacher"
    keywords: Optional[List[str]] = Field(None, description="临时覆盖关键词，不传则用系统设置")
    time_range: Optional[SearchTimeRange] = Field(
        None, description="检索时间范围：one_month / half_year / one_year / custom，不传则不过滤"
    )
    start_date: Optional[date] = Field(None, description="自定义范围的开始日期（time_range=custom 时必填）")
    end_date: Optional[date] = Field(None, description="自定义范围的结束日期（time_range=custom 时必填）")


class AutoSearchStatusOut(BaseModel):
    enabled: bool
    frequency: Frequency
    scheduler_running: bool
    job_scheduled: bool
    next_run_at: Optional[str] = None
    timezone: str
    realtime_interval_minutes: int
    daily_hour: int
    weekly_day_of_week: str
    provider: str
    provider_label: str
    provider_configured: bool
    provider_missing: List[str] = Field(default_factory=list)
    total_teacher: int = 0
    total_student: int = 0
    unread_teacher: int = 0
    unread_student: int = 0
    last_runs: List[AutoSearchRunOut] = Field(default_factory=list)
