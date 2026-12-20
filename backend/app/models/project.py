"""Project ORM model - past project library with iteration tracking."""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    summary = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True, index=True)
    tags = Column(JSON, nullable=True, default=list)
    status = Column(
        SQLEnum("迭代中", "已完结", "已归档", name="project_status"),
        nullable=False,
        default="迭代中",
    )
    source = Column(
        SQLEnum("教师参赛", "指导学生", "独立创建", "参考项目提升", name="project_source"),
        nullable=True,
    )
    source_reference_id = Column(Integer, ForeignKey("reference_projects.id", ondelete="SET NULL"), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    project_competitions = relationship("ProjectCompetition", back_populates="project", cascade="all, delete-orphan")


class ProjectCompetition(Base):
    """Many-to-many association between Project and Competition - allows iteration history."""
    __tablename__ = "project_competitions"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    competition_id = Column(Integer, ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False, index=True)
    participation_type = Column(
        SQLEnum("teacher", "student", name="participation_type"),
        nullable=False,
    )
    evolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    project = relationship("Project", back_populates="project_competitions")
    competition = relationship("Competition")
