"""Project Pydantic schemas."""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class ProjectCompetitionCreate(BaseModel):
    competition_id: int
    participation_type: str = Field(..., pattern="^(teacher|student)$")
    evolution_notes: Optional[str] = None


class ProjectCompetitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    competition_id: int
    participation_type: str
    evolution_notes: Optional[str]
    created_at: datetime
    competition_title: Optional[str] = None
    competition_start_date: Optional[datetime] = None


class ProjectBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    summary: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=50)
    tags: List[str] = []
    status: str = Field("迭代中", pattern="^(迭代中|已完结|已归档)$")
    source: Optional[str] = Field(None, pattern="^(教师参赛|指导学生|独立创建|参考项目提升)$")


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    status: Optional[str] = None
    source: Optional[str] = None


class ProjectOut(ProjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_by: Optional[int]
    created_at: datetime
    updated_at: datetime


class ProjectDetail(ProjectOut):
    project_competitions: List[ProjectCompetitionOut] = []
