"""Student (学生档案) Pydantic schemas."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# 在校状态取值：新增/编辑/导入统一使用这两个值
ENROLLMENT_STATUS_IN_SCHOOL = "在校"
ENROLLMENT_STATUS_GRADUATED = "已毕业"
ENROLLMENT_STATUS_OPTIONS = (ENROLLMENT_STATUS_IN_SCHOOL, ENROLLMENT_STATUS_GRADUATED)


def normalize_enrollment_status(value: Optional[str]) -> str:
    """空值默认「在校」，非法值抛 ValueError（由调用方转成 400/422）。"""
    text = (value or "").strip() if isinstance(value, str) else ""
    if not text:
        return ENROLLMENT_STATUS_IN_SCHOOL
    if text not in ENROLLMENT_STATUS_OPTIONS:
        raise ValueError("在校状态只能是「在校」或「已毕业」")
    return text


class StudentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    gender: Optional[str] = Field(None, max_length=10)
    grade: Optional[str] = Field(None, max_length=30)
    major: Optional[str] = Field(None, max_length=100)
    specialty: Optional[str] = Field(None, max_length=200)
    enrollment_status: str = Field(default=ENROLLMENT_STATUS_IN_SCHOOL, max_length=20)

    @field_validator("enrollment_status", mode="before")
    @classmethod
    def _validate_enrollment_status(cls, value):
        return normalize_enrollment_status(value)


class StudentCreate(StudentBase):
    # 教师创建时忽略该字段（强制归属自己），管理员可指定归属教师
    teacher_id: Optional[int] = None


class StudentUpdate(BaseModel):
    teacher_id: Optional[int] = None
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    gender: Optional[str] = Field(None, max_length=10)
    grade: Optional[str] = Field(None, max_length=30)
    major: Optional[str] = Field(None, max_length=100)
    specialty: Optional[str] = Field(None, max_length=200)
    enrollment_status: Optional[str] = Field(None, max_length=20)

    @field_validator("enrollment_status", mode="before")
    @classmethod
    def _validate_enrollment_status(cls, value):
        return normalize_enrollment_status(value)


class StudentCompetitionItem(BaseModel):
    """只读的参赛汇总条目（来自学生赛事记录中的成员姓名）。"""

    competition_id: int
    competition_title: str
    track_name: Optional[str] = None
    preliminary_result: Optional[str] = None
    final_result: Optional[str] = None
    status: Optional[str] = None


class StudentOut(StudentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    teacher_id: int
    teacher_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    competitions: List[StudentCompetitionItem] = []


class StudentImportFailure(BaseModel):
    """导入失败行：行号 + 姓名 + 原因。"""

    row: int
    name: Optional[str] = None
    reason: str


class StudentImportResult(BaseModel):
    total: int
    success_count: int
    failure_count: int
    created: List[StudentOut] = []
    failures: List[StudentImportFailure] = []
