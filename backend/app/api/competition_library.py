"""备选赛事 API：独立的赛事信息库（与学生 AI 竞赛汇总表对应）。"""
import re
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.competition import Competition
from app.models.competition_library import ChallengeTopic, CompetitionLibrary
from app.models.recommended_competition import RecommendedCompetition
from app.models.user import User
from app.schemas.competition_library import (
    CATEGORY_LABELS,
    VERIFY_STATUSES,
    CategoryCountOut,
    ChallengeFieldCountOut,
    ChallengeTopicListOut,
    ChallengeTopicOut,
    CompetitionLibraryListOut,
    CompetitionLibraryMetaOut,
    CompetitionLibraryOut,
    LibraryOfficialTransferOut,
    LibraryOfficialTransferedOut,
    LibraryTransferOut,
    LibraryTransferRequest,
    LibraryTransferSkippedOut,
    LibraryTransferedOut,
    YearCountOut,
)

router = APIRouter(prefix="/competition-library", tags=["备选赛事"])

SOURCE_NOTE = (
    "数据来源：面向学生的人工智能竞赛全面汇总表（2025—2026），"
    "信息核实截止 2026-10-03；已查证赛事 66 项 + 待确认/备查 21 项。"
)

# 转入优选赛事池时写入的来源标记与类别简称
RECOMMENDED_SOURCE = "备选赛事"
# 直接转入正式赛事时写入的来源标记
OFFICIAL_SOURCE = "备选赛事"
CATEGORY_SHORT = {
    "edu_national": "国家级",
    "enterprise": "企业赛事",
    "international": "国际赛事",
    "industry": "行业专项",
    "pending": "待确认",
}
# 备选赛事分类 → 正式比赛的级别（competitions.level 仅允许五档）
CATEGORY_LEVEL = {
    "edu_national": "国家级",
    "enterprise": "其他",
    "international": "国际级",
    "industry": "其他",
    "pending": "其他",
}

DATE_PATTERNS = (
    (re.compile(r"(\d{4})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})"), "day"),
    (re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"), "day"),
    (re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月"), "month"),
)

KEYWORD_COLUMNS = (
    CompetitionLibrary.name,
    CompetitionLibrary.organizer,
    CompetitionLibrary.ai_track,
    CompetitionLibrary.target_audience,
    CompetitionLibrary.schedule,
    CompetitionLibrary.awards,
    CompetitionLibrary.notes,
)


def _to_out(item: CompetitionLibrary) -> CompetitionLibraryOut:
    data = CompetitionLibraryOut.model_validate(item)
    data.category_label = CATEGORY_LABELS.get(item.category, item.category)
    return data


def _clean(text: Optional[str]) -> str:
    """去掉源表中的 Markdown 加粗标记，并压缩换行/连续空白。"""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


def _first_url(text: Optional[str]) -> Optional[str]:
    """来源链接字段是多行文本，转入时取第一条 http(s) 链接。"""
    for line in (text or "").splitlines():
        url = line.strip()
        if url.startswith(("http://", "https://")):
            return url[:500]
    return None


def _extract_deadline(item: CompetitionLibrary) -> Optional[str]:
    """从周期/说明文本里提取第一个可识别的报名截止或比赛日期。"""
    text = " ".join(filter(None, [_clean(item.schedule), _clean(item.notes)]))
    for pattern, precision in DATE_PATTERNS:
        for match in pattern.finditer(text):
            year, month = int(match.group(1)), int(match.group(2))
            day = int(match.group(3)) if precision == "day" else 0
            if not (2000 <= year <= 2100 and 1 <= month <= 12):
                continue
            if precision == "day" and not (1 <= day <= 31):
                continue
            if precision == "day":
                return f"{year:04d}-{month:02d}-{day:02d}"
            return f"{year:04d}-{month:02d}"
    return None


def _build_description(item: CompetitionLibrary) -> str:
    """优选赛事没有细分字段，把备选赛事的补充信息整理成可读描述。"""
    category = CATEGORY_LABELS.get(item.category, item.category)
    lines = [
        "来源：备选赛事（面向学生的人工智能竞赛汇总表）",
        f"类别 / 查证状态：{category} · {item.verify_status}",
    ]
    for label, value in (
        ("周期与最新届次", item.schedule),
        ("AI 相关赛道", item.ai_track),
        ("面向对象", item.target_audience),
        ("奖金 / 奖项", item.awards),
        ("说明", item.notes),
    ):
        text = _clean(value)
        if text:
            lines.append(f"{label}：{text}")
    return "\n".join(lines)


def _parse_deadline(value: Optional[str]):
    """把从周期文本里提取的日期转成 date，只精确到月份时返回 None。"""
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


@router.post("/transfer-official", response_model=LibraryOfficialTransferOut)
def transfer_to_official(
    payload: LibraryTransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """把备选赛事条目直接写成正式比赛记录（来源标注备选赛事）。

    与 /transfer 的区别：不经过优选赛事池，直接落到正式赛事；同名比赛会被跳过。
    """
    ids = list(dict.fromkeys(payload.ids))
    items = {
        item.id: item
        for item in db.query(CompetitionLibrary).filter(CompetitionLibrary.id.in_(ids)).all()
    }

    names = {
        item.name.strip()[:200]
        for item in items.values()
        if item.name and item.name.strip()
    }
    existing_titles = set()
    if names:
        existing_titles = {
            title.strip()
            for (title,) in db.query(Competition.title).filter(Competition.title.in_(names)).all()
            if title
        }

    transferred: List[LibraryOfficialTransferedOut] = []
    skipped: List[LibraryTransferSkippedOut] = []
    for item_id in ids:
        item = items.get(item_id)
        if item is None:
            skipped.append(LibraryTransferSkippedOut(id=item_id, name="", reason="赛事不存在"))
            continue
        title = item.name.strip()[:200]
        if not title:
            skipped.append(
                LibraryTransferSkippedOut(id=item.id, name=item.name, reason="赛事名称为空")
            )
            continue
        if title in existing_titles:
            skipped.append(
                LibraryTransferSkippedOut(
                    id=item.id, name=item.name, reason="正式赛事中已存在同名比赛"
                )
            )
            continue

        record = Competition(
            title=title,
            organizer=_clean(item.organizer)[:200] or None,
            level=CATEGORY_LEVEL.get(item.category),
            description=_build_description(item),
            official_url=_first_url(item.source_urls),
            registration_deadline=_parse_deadline(_extract_deadline(item)),
            status="待报名",
            weight=3,
            # 备选赛事面向学生赛事，落到学生赛道，避免混入教师赛事工作台
            audience="student",
            source=OFFICIAL_SOURCE,
            created_by=current_user.id,
        )
        db.add(record)
        db.flush()
        existing_titles.add(title)
        transferred.append(
            LibraryOfficialTransferedOut(id=item.id, name=item.name, competition_id=record.id)
        )

    db.commit()
    return LibraryOfficialTransferOut(transferred=transferred, skipped=skipped)


@router.post("/transfer", response_model=LibraryTransferOut)
def transfer_to_recommended(
    payload: LibraryTransferRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """把备选赛事条目写入优选赛事池（audience=student），已转入的条目会被拦截。"""
    ids = list(dict.fromkeys(payload.ids))
    items = {
        item.id: item
        for item in db.query(CompetitionLibrary).filter(CompetitionLibrary.id.in_(ids)).all()
    }

    transferred: List[LibraryTransferedOut] = []
    skipped: List[LibraryTransferSkippedOut] = []
    for item_id in ids:
        item = items.get(item_id)
        if item is None:
            skipped.append(LibraryTransferSkippedOut(id=item_id, name="", reason="赛事不存在"))
            continue
        if item.recommended_id:
            skipped.append(
                LibraryTransferSkippedOut(
                    id=item.id, name=item.name, reason="已转入优选赛事，不能重复转入"
                )
            )
            continue

        record = RecommendedCompetition(
            title=item.name.strip()[:200],
            organizer=_clean(item.organizer)[:200] or None,
            level=CATEGORY_LABELS.get(item.category, item.category)[:50],
            type=CATEGORY_SHORT.get(item.category),
            deadline=_extract_deadline(item),
            description=_build_description(item),
            official_url=_first_url(item.source_urls),
            source=RECOMMENDED_SOURCE,
            is_read=True,
            audience="student",
        )
        db.add(record)
        db.flush()
        item.recommended_id = record.id
        transferred.append(
            LibraryTransferedOut(id=item.id, name=item.name, recommended_id=record.id)
        )

    db.commit()
    return LibraryTransferOut(transferred=transferred, skipped=skipped)


@router.get("/meta", response_model=CompetitionLibraryMetaOut)
def library_meta(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """筛选维度统计：分类、年份、查证状态，以及挑战杯赛题总数。"""
    rows = db.query(
        CompetitionLibrary.category, CompetitionLibrary.verify_status,
        CompetitionLibrary.start_year, CompetitionLibrary.end_year,
    ).all()

    category_counter: dict = {}
    status_counter: dict = {}
    year_counter: dict = {}
    for category, status, start_year, end_year in rows:
        category_counter[category] = category_counter.get(category, 0) + 1
        status_counter[status] = status_counter.get(status, 0) + 1
        if start_year:
            for year in range(start_year, (end_year or start_year) + 1):
                year_counter[year] = year_counter.get(year, 0) + 1

    categories = [
        CategoryCountOut(value=value, label=label, count=category_counter.get(value, 0))
        for value, label in CATEGORY_LABELS.items()
    ]
    statuses = [
        CategoryCountOut(value=value, label=value, count=status_counter.get(value, 0))
        for value in VERIFY_STATUSES
        if status_counter.get(value)
    ]
    years = [
        YearCountOut(year=year, count=count)
        for year, count in sorted(year_counter.items())
    ]
    topic_total = db.query(func.count(ChallengeTopic.id)).scalar() or 0

    return CompetitionLibraryMetaOut(
        total=len(rows),
        categories=categories,
        years=years,
        statuses=statuses,
        topic_total=topic_total,
        source_note=SOURCE_NOTE,
    )


@router.get("/challenge-topics", response_model=ChallengeTopicListOut)
def list_challenge_topics(
    keyword: Optional[str] = Query(None, description="按赛题名称/发榜单位搜索"),
    field: Optional[str] = Query(None, description="按领域筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(ChallengeTopic)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(ChallengeTopic.title.like(like), ChallengeTopic.issuer.like(like))
        )
    if field:
        query = query.filter(ChallengeTopic.field == field)
    total = query.count()
    items = (
        query.order_by(ChallengeTopic.seq.asc(), ChallengeTopic.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return ChallengeTopicListOut(
        total=total,
        page=page,
        page_size=page_size,
        items=[ChallengeTopicOut.model_validate(item) for item in items],
    )


@router.get("/challenge-topics/fields", response_model=List[ChallengeFieldCountOut])
def challenge_topic_fields(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        db.query(ChallengeTopic.field, func.count(ChallengeTopic.id))
        .group_by(ChallengeTopic.field)
        .order_by(func.count(ChallengeTopic.id).desc())
        .all()
    )
    return [
        ChallengeFieldCountOut(value=field or "未标注", count=count) for field, count in rows
    ]


@router.get("", response_model=CompetitionLibraryListOut)
def list_library(
    keyword: Optional[str] = Query(None, description="关键词，匹配名称/主办方/赛道/对象/时间/奖项/说明"),
    category: Optional[str] = Query(None, description="分类：edu_national/enterprise/international/industry/pending"),
    year: Optional[int] = Query(None, ge=2000, le=2100, description="年份，命中区间覆盖该年的赛事"),
    verify_status: Optional[str] = Query(None, description="查证状态：已查证/待确认/备查"),
    sort: Optional[str] = Query("default", description="default=原表顺序，name=按名称"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(CompetitionLibrary)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(or_(*[column.like(like) for column in KEYWORD_COLUMNS]))
    if category:
        query = query.filter(CompetitionLibrary.category == category)
    if verify_status:
        query = query.filter(CompetitionLibrary.verify_status == verify_status)
    if year:
        query = query.filter(
            CompetitionLibrary.start_year <= year,
            CompetitionLibrary.end_year >= year,
        )

    total = query.count()
    if sort == "name":
        query = query.order_by(CompetitionLibrary.name.asc(), CompetitionLibrary.id.asc())
    else:
        query = query.order_by(CompetitionLibrary.sort_order.asc(), CompetitionLibrary.id.asc())
    items = query.offset((page - 1) * page_size).limit(page_size).all()

    return CompetitionLibraryListOut(
        total=total,
        page=page,
        page_size=page_size,
        items=[_to_out(item) for item in items],
    )


@router.get("/{item_id}", response_model=CompetitionLibraryOut)
def library_detail(
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = db.query(CompetitionLibrary).filter(CompetitionLibrary.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="赛事不存在")
    return _to_out(item)
