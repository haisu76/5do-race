"""Teacher profile ORM model - 教师档案（教师名册）。

教师档案是一份独立名录，不绑定登录账号（users），仅记录教师的基础信息。
"""
from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.sql import func

from app.db.base import Base


class TeacherProfile(Base):
    """教师档案基础信息。"""

    __tablename__ = "teacher_profiles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False, index=True)
    gender = Column(String(10), nullable=True)
    department = Column(String(100), nullable=True, index=True)
    contact = Column(String(100), nullable=True)
    research_area = Column(String(200), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
