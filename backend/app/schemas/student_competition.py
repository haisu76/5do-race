"""StudentCompetition Pydantic schemas."""
from datetime import datetime
from typing import List, Optional, Any
from pydantic import BaseModel, Field, ConfigDict


class StudentMemberBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    student_no: Optional[str] = Field(None, max_length=50)
    role: Optional[str] = Field("队员", max_length=50)


class StudentMemberCreate(StudentMemberBase):
    pass


class StudentMemberOut(StudentMemberBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class StudentCompetitionBase(BaseModel):
    teacher_id: int
    competition_id: int
    team_name: Optional[str] = Field(None, max_length=100)
    track_name: Optional[str] = Field(None, max_length=100)
    preliminary_result: Optional[str] = Field(None, max_length=100)
    final_result: Optional[str] = Field(None, max_length=100)
    student_count: Optional[int] = None
    award: Optional[str] = Field(None, max_length=50)
    status: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = None


class StudentCompetitionCreate(StudentCompetitionBase):
    members: List[StudentMemberCreate] = []


class StudentCompetitionUpdate(BaseModel):
    team_name: Optional[str] = None
    track_name: Optional[str] = None
    preliminary_result: Optional[str] = None
    final_result: Optional[str] = None
    student_count: Optional[int] = None
    award: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    members: Optional[List[StudentMemberCreate]] = None


class StudentCompetitionOut(StudentCompetitionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    members: List[StudentMemberOut] = []


class StudentCompetitionWithRelations(StudentCompetitionOut):
    teacher_name: Optional[str] = None
    competition_title: Optional[str] = None
    competition_organizer: Optional[str] = None
    competition_level: Optional[str] = None
    competition_type: Optional[Any] = None
    competition_weight: Optional[int] = None
    competition_preliminary_date: Optional[datetime] = None
    competition_final_date: Optional[datetime] = None
    competition_award_setup: Optional[str] = None


class StudentCompetitionImportFailure(BaseModel):
    row: int
    competition_title: Optional[str] = None
    team_name: Optional[str] = None
    reason: str


class StudentCompetitionImportResult(BaseModel):
    total: int
    success_count: int
    failure_count: int
    created: List[StudentCompetitionWithRelations] = []
    failures: List[StudentCompetitionImportFailure] = []
