"""TeacherCompetition Pydantic schemas."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class TeacherCompetitionBase(BaseModel):
    user_id: int
    competition_id: int
    role: str = Field("队员", pattern="^(队长|队员)$")
    team_name: Optional[str] = Field(None, max_length=100)
    track_name: Optional[str] = Field(None, max_length=100)
    preliminary_result: Optional[str] = Field(None, max_length=100)
    final_result: Optional[str] = Field(None, max_length=100)
    final_rank: Optional[str] = Field(None, max_length=100)
    award: Optional[str] = Field(None, max_length=50)
    result_notes: Optional[str] = None


class TeacherCompetitionCreate(TeacherCompetitionBase):
    pass


class TeacherCompetitionUpdate(BaseModel):
    role: Optional[str] = None
    team_name: Optional[str] = None
    track_name: Optional[str] = None
    preliminary_result: Optional[str] = None
    final_result: Optional[str] = None
    final_rank: Optional[str] = None
    award: Optional[str] = None
    result_notes: Optional[str] = None


class TeacherCompetitionOut(TeacherCompetitionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class TeacherCompetitionWithRelations(TeacherCompetitionOut):
    user_name: Optional[str] = None
    competition_title: Optional[str] = None
    competition_status: Optional[str] = None
