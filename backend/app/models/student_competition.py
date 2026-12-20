"""StudentCompetition ORM model - records of teachers guiding students."""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class StudentCompetition(Base):
    __tablename__ = "student_competitions"

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    competition_id = Column(Integer, ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False, index=True)
    team_name = Column(String(100), nullable=True)
    track_name = Column(String(100), nullable=True)
    preliminary_result = Column(String(100), nullable=True)
    final_result = Column(String(100), nullable=True)
    student_count = Column(Integer, nullable=True, default=0)
    award = Column(String(50), nullable=True)
    status = Column(String(20), nullable=True, default="待报名", comment="比赛状态：未参赛、待报名、已报名、初赛中、决赛中、已完结")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    teacher = relationship("User")
    competition = relationship("Competition", back_populates="student_competitions")
    members = relationship("StudentMember", back_populates="student_competition", cascade="all, delete-orphan")


class StudentMember(Base):
    __tablename__ = "student_members"

    id = Column(Integer, primary_key=True, index=True)
    student_competition_id = Column(
        Integer, ForeignKey("student_competitions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = Column(String(50), nullable=False)
    student_no = Column(String(50), nullable=True)
    role = Column(String(50), nullable=True, default="队员")

    student_competition = relationship("StudentCompetition", back_populates="members")
