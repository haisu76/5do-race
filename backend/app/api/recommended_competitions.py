"""RecommendedCompetition API routes - search & manage web-found competitions."""
import logging
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_admin, get_current_user
from app.db.session import get_db
from app.models.competition import Competition
from app.models.competition_library import CompetitionLibrary
from app.models.user import User
from app.models.recommended_competition import RecommendedCompetition
from app.schemas.recommended_competition import (
    RecommendedCompetitionOut,
    RecommendedCompetitionUpdate,
    RecommendedPromoteOut,
    SearchRequest,
)
from app.schemas.competition import CompetitionOut
from app.services.auto_search_service import (
    assess_and_screen,
    build_queries,
    close_search_service,
    persist_item,
    result_fingerprint,
)
from app.services.competition_search_service import (
    SearchServiceError,
    enrich_item_details,
    get_search_service,
)
from app.services.search_time_filter import filter_items, resolve_window


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recommended-competitions", tags=["优选赛事"])


@router.get("", response_model=List[RecommendedCompetitionOut])
def list_recommended(
    keyword: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    audience: Optional[str] = Query(None, description="teacher / student，不传则返回全部"),
    is_promoted: Optional[bool] = Query(None, description="是否已转入正式比赛库"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(RecommendedCompetition)
    if keyword:
        query = query.filter(
            or_(
                RecommendedCompetition.title.contains(keyword),
                RecommendedCompetition.organizer.contains(keyword),
            )
        )
    if type:
        query = query.filter(RecommendedCompetition.type == type)
    if audience in ("teacher", "student"):
        query = query.filter(RecommendedCompetition.audience == audience)
    if is_promoted is not None:
        query = query.filter(RecommendedCompetition.is_promoted.is_(is_promoted))
    return (
        query.order_by(
            RecommendedCompetition.is_past_reference.asc(),
            RecommendedCompetition.created_at.desc(),
        ).all()
    )


@router.post("/search", response_model=List[RecommendedCompetitionOut])
async def search_competitions(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """手动搜索比赛并保存结果（实时执行，返回本次命中的记录）。

    可传 time_range 限定时间范围：one_month / half_year / one_year / custom，
    按报名截止时间过滤，没有截止时间时用比赛日期兜底。
    """
    keyword = payload.keyword.strip()
    audience = payload.audience

    try:
        window = resolve_window(payload.time_range, payload.start_date, payload.end_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    search_service = None
    try:
        search_service = get_search_service()
        search_results: List[dict] = []
        seen: set = set()
        for query in build_queries(keyword, audience):
            try:
                batch = await search_service.search(
                    keyword,
                    limit=settings.SEARCH_RESULT_LIMIT,
                    query=query,
                )
            except SearchServiceError as exc:
                logger.error("Search service unavailable for keyword '%s': %s", keyword, exc)
                raise HTTPException(status_code=503, detail=str(exc))
            except Exception:
                logger.exception("Search service failed for keyword '%s'", keyword)
                raise HTTPException(status_code=503, detail="搜索服务暂时不可用，请稍后重试")
            for item in batch:
                key = (
                    (item.get("official_url") or "").strip().lower()
                    or (item.get("title") or "").strip().lower()
                )
                if key in seen:
                    continue
                seen.add(key)
                search_results.append(item)
    finally:
        await close_search_service(search_service)

    # 研判 + 筛选：赛后/过期/明显不适合的丢弃，过去一年内的过期比赛标记往届参考
    search_results, _ = assess_and_screen(search_results, audience)
    # 详情页补全报名截止/级别/主办方后复核一次
    await enrich_item_details(search_results)
    search_results, _ = assess_and_screen(search_results, audience)

    search_results = filter_items(search_results, window)

    provider = getattr(search_service, "provider_name", None)
    for item in search_results:
        persist_item(db, item, audience=audience, keyword=keyword, provider=provider)
    db.commit()

    results: List[RecommendedCompetition] = []
    seen_ids = set()
    for item in search_results:
        record = (
            db.query(RecommendedCompetition)
            .filter(RecommendedCompetition.url_hash == result_fingerprint(audience, item))
            .first()
        )
        if record is not None and record.id not in seen_ids:
            seen_ids.add(record.id)
            results.append(record)
    return results


def _parse_deadline(value: Optional[str]):
    """把优选赛事的截止日期字符串转换为 date，无法识别时返回 None。"""
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


@router.post("/{comp_id}/promote", response_model=RecommendedPromoteOut, status_code=201)
def promote_recommended(
    comp_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """一键转入正式比赛库（仅管理员），重复转入会被拒绝。"""
    rec = db.query(RecommendedCompetition).filter(RecommendedCompetition.id == comp_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="优选赛事不存在")
    if rec.is_promoted or rec.competition_id:
        raise HTTPException(status_code=400, detail="该优选赛事已转入正式比赛库，不能重复转入")
    if rec.is_past_reference:
        raise HTTPException(
            status_code=400,
            detail="该条目为往届参考，不能直接转入正式比赛库；请先找到最新一届的报名/通知",
        )

    competition = Competition(
        title=rec.title,
        organizer=rec.organizer,
        level=rec.level,
        type=[rec.type] if rec.type else None,
        description=rec.description,
        official_url=rec.official_url,
        registration_deadline=_parse_deadline(rec.deadline),
        status="待报名",
        weight=3,
        # 保留推荐条目的赛道归属，学生赛道不能落成教师赛事
        audience=rec.audience if rec.audience in ("teacher", "student") else "both",
        source="优选赛事",
        created_by=current_user.id,
    )
    db.add(competition)
    db.flush()

    rec.is_promoted = True
    rec.competition_id = competition.id
    db.commit()
    logger.info(
        "优选赛事转入正式库成功: rec_id=%s competition_id=%s user_id=%s title=%s",
        rec.id,
        competition.id,
        current_user.id,
        rec.title[:60],
    )
    db.refresh(competition)
    db.refresh(rec)

    return RecommendedPromoteOut(
        competition=CompetitionOut.model_validate(competition),
        recommended=RecommendedCompetitionOut.model_validate(rec),
    )


@router.put("/{comp_id}", response_model=RecommendedCompetitionOut)
def update_recommended(
    comp_id: int,
    payload: RecommendedCompetitionUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    comp = db.query(RecommendedCompetition).filter(RecommendedCompetition.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="优选赛事不存在")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(comp, k, v)
    db.commit()
    db.refresh(comp)
    return comp


@router.delete("/{comp_id}", status_code=204)
def delete_recommended(
    comp_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    comp = db.query(RecommendedCompetition).filter(RecommendedCompetition.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="优选赛事不存在")
    # 同步解除备选赛事条目的转入关联，避免残留的 recommended_id 让条目永久显示「已转入」
    db.query(CompetitionLibrary).filter(
        CompetitionLibrary.recommended_id == comp_id
    ).update({CompetitionLibrary.recommended_id: None}, synchronize_session=False)
    db.delete(comp)
    db.commit()
