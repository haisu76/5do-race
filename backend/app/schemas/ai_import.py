"""智能导入（DeepSeek）Pydantic schemas。"""
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ParseMeta(BaseModel):
    """解析到的附加信息：现有项目字段无法直接承载，用于预览展示。"""

    competition_name: str = ""
    year: str = ""
    team: str = ""
    leader: str = ""
    tech_points: List[str] = []


class PreviewOut(BaseModel):
    target: Literal["project", "reference"]
    source_type: Literal["file", "url"]
    source_name: str
    source_url: Optional[str] = None
    text_length: int
    text_preview: str
    fields: Dict[str, Any]
    meta: ParseMeta
    warnings: List[str] = []


class ConfirmRequest(BaseModel):
    target: Literal["project", "reference"]
    fields: Dict[str, Any]


class ConfirmOut(BaseModel):
    target: Literal["project", "reference"]
    id: int
    title: str


class AiImportStatusOut(BaseModel):
    enabled: bool
    configured: bool
    ready: bool
    model: str
    message: str = ""


class AiImportConfigOut(BaseModel):
    enabled: bool
    base_url: str
    model: str
    api_key_set: bool
    api_key_masked: str = ""


class AiImportConfigUpdate(BaseModel):
    enabled: bool = False
    base_url: str = Field("", max_length=300)
    model: str = Field("", max_length=100)
    api_key: Optional[str] = Field(None, max_length=300, description="留空表示不修改现有密钥")
    clear_api_key: bool = False
