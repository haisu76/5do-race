"""TeacherCompetition ORM model - records of teachers participating in competitions."""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class TeacherCompetition(Base):
    __tablename__ = "teacher_competitions"
    __table_args__ = (UniqueConstraint("user_id", "competition_id", name="uq_user_competition"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    competition_id = Column(Integer, ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(SQLEnum("队长", "队员", name="teacher_role"), nullable=False, default="队员")
    team_name = Column(String(100), nullable=True)
    track_name = Column(String(100), nullable=True)
    preliminary_result = Column(String(100), nullable=True)
    final_result = Column(String(100), nullable=True)
    final_rank = Column(String(100), nullable=True)
    award = Column(String(50), nullable=True)
    result_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User")
    competition = relationship("Competition", back_populates="teacher_competitions")
