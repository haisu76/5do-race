"""SystemSetting Pydantic schemas."""
from typing import Optional, Dict
from pydantic import BaseModel, Field


class SettingUpdate(BaseModel):
    key: str = Field(..., max_length=100)
    value: Optional[str] = None


class SettingOut(BaseModel):
    key: str
    value: Optional[str] = None
    description: Optional[str] = None


class SettingsMapOut(BaseModel):
    """All settings as a flat key-value map."""
    settings: Dict[str, Optional[str]]