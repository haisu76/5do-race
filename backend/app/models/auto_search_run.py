"""AutoSearchRun model - execution log of automatic competition searches."""
from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func

from app.db.base import Base


class AutoSearchRun(Base):
    __tablename__ = "auto_search_runs"

    id = Column(Integer, primary_key=True, index=True)
    audience = Column(String(20), nullable=False, index=True, comment="teacher / student")
    trigger = Column(String(20), nullable=False, default="manual", comment="manual / scheduled")
    frequency = Column(String(20), nullable=True, comment="触发时使用的频率配置")
    provider = Column(String(30), nullable=True, comment="本次使用的数据源")
    keywords = Column(Text, nullable=True, comment="本次搜索的关键词，逗号分隔")
    status = Column(
        String(20),
        nullable=False,
        default="queued",
        index=True,
        comment="queued / running / success / failed / skipped",
    )
    total_found = Column(Integer, nullable=False, default=0, comment="抓取到的原始结果数")
    total_saved = Column(Integer, nullable=False, default=0, comment="新入库结果数")
    total_duplicated = Column(Integer, nullable=False, default=0, comment="重复结果数")
    error = Column(Text, nullable=True, comment="错误信息")
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
