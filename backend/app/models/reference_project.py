"""ReferenceProject ORM model - inspiration library."""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, JSON
from sqlalchemy.sql import func

from app.db.base import Base


class ReferenceProject(Base):
    __tablename__ = "reference_projects"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    source = Column(String(500), nullable=True)
    source_date = Column(String(50), nullable=True, comment="来源时间，如：2024-03、2024年")
    category = Column(String(50), nullable=True, index=True)
    tags = Column(JSON, nullable=True, default=list)
    is_used = Column(Boolean, nullable=False, default=False)
    attention_level = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        index=True,
        comment="关注指数：0 未关注，1-3 星",
    )
    is_favorite = Column(
        Boolean, nullable=False, default=False, server_default="0", comment="是否关注（兼容旧字段，等同 attention_level > 0）"
    )
    favorited_at = Column(DateTime(timezone=True), nullable=True, comment="首次关注时间")
    promoted_project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
