"""Teacher profile (教师档案) Pydantic schemas."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

GENDER_OPTIONS = ("男", "女")


def normalize_gender(value: Optional[str]) -> Optional[str]:
    """空值返回 None，非法值抛 ValueError（由调用方转成 400/422）。"""
    text = (value or "").strip() if isinstance(value, str) else ""
    if not text:
        return None
    if text not in GENDER_OPTIONS:
        raise ValueError("性别只能是「男」或「女」")
    return text


class TeacherProfileBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    gender: Optional[str] = Field(None, max_length=10)
    department: Optional[str] = Field(None, max_length=100)
    contact: Optional[str] = Field(None, max_length=100)
    research_area: Optional[str] = Field(None, max_length=200)

    @field_validator("gender", mode="before")
    @classmethod
    def _validate_gender(cls, value):
        return normalize_gender(value)


class TeacherProfileCreate(TeacherProfileBase):
    pass


class TeacherProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    gender: Optional[str] = Field(None, max_length=10)
    department: Optional[str] = Field(None, max_length=100)
    contact: Optional[str] = Field(None, max_length=100)
    research_area: Optional[str] = Field(None, max_length=200)

    @field_validator("gender", mode="before")
    @classmethod
    def _validate_gender(cls, value):
        return normalize_gender(value)


class TeacherProfileOut(TeacherProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
