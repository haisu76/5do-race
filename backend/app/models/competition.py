"""Competition ORM model - shared competition information library."""
from datetime import date, datetime
from sqlalchemy import Column, Integer, String, Boolean, Date, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class Competition(Base):
    __tablename__ = "competitions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    session = Column(String(50), nullable=True, comment="届次，如：2024年第16届")
    organizer = Column(String(200), nullable=True, comment="主办方")
    host = Column(String(200), nullable=True, comment="承办方")
    location = Column(String(200), nullable=True)
    level = Column(
        String(20), nullable=True, comment="级别：国际级、国家级、省级、校级、其他"
    )
    scale = Column(Integer, nullable=True)
    status = Column(
        String(20), nullable=True, default="待报名",
        comment="比赛状态：未参赛、待报名、已报名、初赛中、决赛中、已完结"
    )
    audience = Column(
        String(20), nullable=False, default="both",
        comment="归属：teacher=教师赛道、student=学生赛道、both=通用"
    )
    type = Column(JSON, nullable=True, comment="比赛类型，支持多选：CTF、对抗赛、实践赛、作品赛、其他")
    description = Column(Text, nullable=True)
    official_url = Column(String(500), nullable=True)
    participants = Column(String(500), nullable=True, comment="参与人员（多人以逗号分隔）")
    work_name = Column(String(200), nullable=True, comment="作品名称")
    preliminary_date = Column(Date, nullable=True, comment="初赛时间")
    final_date = Column(Date, nullable=True, comment="决赛时间")
    preliminary_format = Column(Text, nullable=True, comment="初赛形式")
    final_format = Column(Text, nullable=True, comment="决赛形式")
    award_setup = Column(
        Text, nullable=True,
        comment="奖项设置：这场比赛设置的奖项、名额与奖励规则（属于比赛信息，非参赛结果）",
    )
    registration_deadline = Column(Date, nullable=True, comment="报名截止时间")
    is_independent_track = Column(Boolean, nullable=False, default=False, comment="高校是否独立赛道")
    weight = Column(Integer, nullable=False, default=3, index=True, comment="推荐指数：1-5 星，星级越高越推荐")
    source = Column(
        String(30), nullable=True,
        comment="来源：优选赛事 / 备选赛事 / 手工录入，用于追溯比赛记录的转入路径",
    )
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    teacher_competitions = relationship("TeacherCompetition", back_populates="competition", cascade="all, delete-orphan")
    student_competitions = relationship("StudentCompetition", back_populates="competition", cascade="all, delete-orphan")