"""备选赛事 ORM 模型。

与教师赛事（competitions）、学生赛事记录（student_competitions）完全解耦：
这里是"可参考的赛事信息库"，只沉淀赛事本身的资料，不承载本团队的参赛记录。
数据来源：面向学生的人工智能竞赛全面汇总表（2025-2026）。
"""
from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.db.base import Base


class CompetitionLibrary(Base):
    __tablename__ = "competition_library"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(300), nullable=False, index=True, comment="赛事名称")
    category = Column(
        String(40),
        nullable=False,
        index=True,
        comment="来源族：edu_national / enterprise / international / industry / pending",
    )
    organizer = Column(Text, nullable=True, comment="主办/承办方")
    ai_track = Column(Text, nullable=True, comment="AI 相关赛道")
    target_audience = Column(Text, nullable=True, comment="面向对象")
    schedule = Column(Text, nullable=True, comment="周期与最新届次/时间")
    awards = Column(Text, nullable=True, comment="奖金/奖项")
    notes = Column(Text, nullable=True, comment="说明/备注")
    source_urls = Column(Text, nullable=True, comment="来源链接，多行分隔")
    verify_status = Column(
        String(20), nullable=False, default="待确认", server_default="待确认", index=True,
        comment="查证状态：已查证 / 待确认 / 备查",
    )
    start_year = Column(Integer, nullable=True, index=True, comment="时间规整后的起始年份")
    end_year = Column(Integer, nullable=True, index=True, comment="时间规整后的结束年份")
    sort_order = Column(Integer, nullable=False, default=0, server_default="0", index=True)
    source_sheet = Column(String(200), nullable=True, comment="来源工作表")
    source_row = Column(Integer, nullable=True, comment="来源行号（1 起）")
    dedupe_key = Column(String(320), nullable=False, unique=True, index=True, comment="去重键：赛事名称+年份")
    recommended_id = Column(
        Integer,
        nullable=True,
        index=True,
        comment="转入后的优选赛事记录 ID，用于标记已转入并拦截重复推送",
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ChallengeTopic(Base):
    """2026 挑战杯"揭榜挂帅"赛题，属于备选赛事的附属资料，不参与赛事条数统计。"""

    __tablename__ = "challenge_topics"

    id = Column(Integer, primary_key=True, index=True)
    seq = Column(Integer, nullable=True, comment="原表序号")
    field = Column(String(100), nullable=True, index=True, comment="领域")
    issuer = Column(String(300), nullable=True, comment="发榜单位")
    title = Column(String(500), nullable=False, index=True, comment="赛题名称")
    year = Column(Integer, nullable=True, index=True, comment="赛题年份")
    dedupe_key = Column(String(600), nullable=False, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
