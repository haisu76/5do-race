"""Student ORM model - 学生档案（学生名册）。"""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class Student(Base):
    """学生档案基础信息，参赛情况按姓名从学生赛事记录自动汇总。"""

    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("teacher_id", "name", name="uq_student_teacher_name"),)

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(50), nullable=False, index=True)
    gender = Column(String(10), nullable=True)
    grade = Column(String(30), nullable=True)
    major = Column(String(100), nullable=True)
    specialty = Column(String(200), nullable=True)
    # 在校状态：在校 / 已毕业，历史数据默认在校
    enrollment_status = Column(String(20), nullable=False, server_default="在校", default="在校")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    teacher = relationship("User")
