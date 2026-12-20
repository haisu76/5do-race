"""访问白名单相关数据模型。"""
from typing import List

from pydantic import BaseModel, Field


class IpWhitelistStatusOut(BaseModel):
    enabled: bool
    entries: List[str] = Field(default_factory=list)
    entries_text: str = ""
    current_ip: str = ""
    current_ip_allowed: bool = True
    current_ip_is_loopback: bool = False
    trust_proxy_headers: bool = True


class IpWhitelistUpdate(BaseModel):
    enabled: bool
    entries: List[str] = Field(default_factory=list)
    # 当前管理员 IP 不在白名单内时，需显式确认才允许保存
    force: bool = False
