"""Statistics Pydantic schemas."""
from typing import Dict, List, Optional
from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_competitions: int
    total_teacher_competitions: int
    total_student_competitions: int
    total_projects: int
    total_reference_projects: int
    total_awards: int
    by_level: Dict[str, int]
    by_type: Dict[str, int]
    by_award: Dict[str, int]
    recent_activities: List[dict]


class AwardYearPoint(BaseModel):
    year: int
    count: int


class AwardCompetitionRank(BaseModel):
    competition_id: int
    title: str
    count: int


class AwardItem(BaseModel):
    record_id: int
    audience: str  # 教师 / 学生
    competition_id: int
    competition_title: str
    level: str
    type: List[str] = []
    year: Optional[int] = None
    award: str
    participant: str
    team_name: Optional[str] = None
    teacher_name: Optional[str] = None


class AwardStats(BaseModel):
    total_awards: int
    teacher_awards: int
    student_awards: int
    competition_count: int
    by_award: Dict[str, int]
    by_level: Dict[str, int]
    by_type: Dict[str, int]
    by_audience: Dict[str, int]
    by_year: List[AwardYearPoint]
    by_competition: List[AwardCompetitionRank]
    available_years: List[int]
    available_awards: List[str]
    items: List[AwardItem]
