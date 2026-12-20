"""RecommendedCompetition model - competitions found from web search."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.sql import func

from app.db.base import Base


class RecommendedCompetition(Base):
    __tablename__ = "recommended_competitions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    organizer = Column(String(200), nullable=True)
    level = Column(String(50), nullable=True)
    type = Column(String(50), nullable=True, index=True)
    deadline = Column(String(50), nullable=True, comment="报名截止日期")
    description = Column(Text, nullable=True)
    official_url = Column(String(500), nullable=True)
    source = Column(String(100), nullable=True, comment="来源网站")
    is_read = Column(Boolean, default=False, comment="是否已读")
    audience = Column(
        String(20),
        nullable=False,
        default="teacher",
        server_default="teacher",
        index=True,
        comment="适用对象：teacher（教师比赛）/ student（学生比赛）",
    )
    keyword = Column(String(100), nullable=True, index=True, comment="命中的搜索关键词")
    provider = Column(String(30), nullable=True, comment="抓取所用的数据源")
    url_hash = Column(String(64), nullable=True, index=True, comment="去重指纹")
    last_seen_at = Column(DateTime(timezone=True), nullable=True, comment="最近一次被抓取到的时间")
    # 规则研判结果（启发式，可人工复核）
    suitability = Column(String(20), nullable=True, comment="适合高校/待人工确认/不适合高校")
    track_info = Column(String(100), nullable=True, comment="识别到的赛道，如 教师赛道 · 高校组")
    edition = Column(String(30), nullable=True, comment="届次，如 第十届")
    edition_year = Column(Integer, nullable=True, comment="最近一届年份")
    audience_fit = Column(String(30), nullable=True, comment="与当前适用对象的匹配，如 教师赛道")
    is_past_reference = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="是否往届参考（往届不可直接报名）",
    )
    assessment_basis = Column(Text, nullable=True, comment="研判依据（命中的关键词/日期/届次）")
    is_promoted = Column(Boolean, nullable=False, default=False, comment="是否已转入正式比赛库")
    competition_id = Column(
        Integer,
        ForeignKey("competitions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="转入后的正式比赛 ID",
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
