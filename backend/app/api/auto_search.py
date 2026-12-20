"""Auto search API routes - configuration, status, manual trigger and run history."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.core.deps import get_current_admin
from app.db.session import get_db
from app.models.auto_search_run import AutoSearchRun
from app.models.recommended_competition import RecommendedCompetition
from app.models.user import User
from app.schemas.auto_search import (
    AutoSearchConfigOut,
    AutoSearchConfigUpdate,
    AutoSearchRunOut,
    AutoSearchRunRequest,
    AutoSearchStatusOut,
)
from app.services import settings_service
from app.services.auto_search_scheduler import auto_search_scheduler
from app.services.auto_search_service import schedule_background_runs
from app.services.competition_search_service import provider_status
from app.services.search_time_filter import resolve_window


router = APIRouter(prefix="/auto-search", tags=["比赛推荐"])


def _join_keywords(keywords: Optional[List[str]]) -> str:
    cleaned = settings_service.parse_keywords(",".join(keywords or []))
    return ",".join(cleaned)


def _build_config(db: Session) -> AutoSearchConfigOut:
    status = provider_status()
    return AutoSearchConfigOut(
        enabled=settings_service.get_auto_search_enabled(db),
        frequency=settings_service.get_auto_search_frequency(db),
        teacher_keywords=settings_service.get_auto_search_keywords(db, "teacher"),
        student_keywords=settings_service.get_auto_search_keywords(db, "student"),
        teacher_keywords_raw=settings_service.get_raw_auto_search_keywords(db, "teacher"),
        student_keywords_raw=settings_service.get_raw_auto_search_keywords(db, "student"),
        search_keyword=settings_service.get_setting(db, settings_service.SEARCH_KEYWORD_KEY, "") or "",
        provider=status["provider"],
        provider_label=status["label"],
        provider_configured=status["configured"],
        provider_missing=status["missing"],
        max_keywords=app_settings.AUTO_SEARCH_MAX_KEYWORDS,
        timezone=app_settings.AUTO_SEARCH_TIMEZONE,
        realtime_interval_minutes=app_settings.AUTO_SEARCH_REALTIME_INTERVAL_MINUTES,
        daily_hour=app_settings.AUTO_SEARCH_DAILY_HOUR,
        weekly_day_of_week=app_settings.AUTO_SEARCH_WEEKLY_DAY_OF_WEEK,
        last_teacher_run_at=settings_service.get_setting(
            db, settings_service.LAST_RUN_SETTING_KEYS["teacher"]
        ),
        last_student_run_at=settings_service.get_setting(
            db, settings_service.LAST_RUN_SETTING_KEYS["student"]
        ),
    )


@router.get("/config", response_model=AutoSearchConfigOut)
def get_auto_search_config(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """获取比赛推荐配置（启用状态、频率、两套关键词、数据源状态）。"""
    return _build_config(db)


@router.put("/config", response_model=AutoSearchConfigOut)
def update_auto_search_config(
    payload: AutoSearchConfigUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """更新比赛推荐配置；启用状态/频率变更会立即重建定时任务。"""
    if payload.enabled is not None:
        settings_service.set_setting(
            db, settings_service.AUTO_SEARCH_ENABLED_KEY, "true" if payload.enabled else "false"
        )
    if payload.frequency is not None:
        settings_service.set_setting(db, settings_service.AUTO_SEARCH_FREQUENCY_KEY, payload.frequency)
    if payload.teacher_keywords is not None:
        settings_service.set_setting(
            db, settings_service.AUTO_SEARCH_TEACHER_KEYWORDS_KEY, _join_keywords(payload.teacher_keywords)
        )
    if payload.student_keywords is not None:
        settings_service.set_setting(
            db, settings_service.AUTO_SEARCH_STUDENT_KEYWORDS_KEY, _join_keywords(payload.student_keywords)
        )

    auto_search_scheduler.reload()
    return _build_config(db)


def _count_results(db: Session, audience: str, unread_only: bool = False) -> int:
    query = db.query(func.count(RecommendedCompetition.id)).filter(
        RecommendedCompetition.audience == audience
    )
    if unread_only:
        query = query.filter(RecommendedCompetition.is_read.is_(False))
    return query.scalar() or 0


@router.get("/status", response_model=AutoSearchStatusOut)
def get_auto_search_status(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """查看调度器运行状态、下次执行时间、数据源与结果统计。"""
    scheduler_status = auto_search_scheduler.status()
    provider = provider_status()
    last_runs = (
        db.query(AutoSearchRun)
        .order_by(AutoSearchRun.id.desc())
        .limit(10)
        .all()
    )
    return AutoSearchStatusOut(
        enabled=settings_service.get_auto_search_enabled(db),
        frequency=settings_service.get_auto_search_frequency(db),
        scheduler_running=scheduler_status["running"],
        job_scheduled=scheduler_status["job_scheduled"],
        next_run_at=scheduler_status["next_run_at"],
        timezone=scheduler_status["timezone"],
        realtime_interval_minutes=scheduler_status["realtime_interval_minutes"],
        daily_hour=scheduler_status["daily_hour"],
        weekly_day_of_week=scheduler_status["weekly_day_of_week"],
        provider=provider["provider"],
        provider_label=provider["label"],
        provider_configured=provider["configured"],
        provider_missing=provider["missing"],
        total_teacher=_count_results(db, "teacher"),
        total_student=_count_results(db, "student"),
        unread_teacher=_count_results(db, "teacher", unread_only=True),
        unread_student=_count_results(db, "student", unread_only=True),
        last_runs=[AutoSearchRunOut.model_validate(run) for run in last_runs],
    )


@router.post("/run", response_model=List[AutoSearchRunOut], status_code=202)
async def trigger_auto_search(
    payload: AutoSearchRunRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """立即执行一次搜索（异步执行，可通过 /auto-search/runs 查看进度）。"""
    provider = provider_status()
    if not provider["configured"]:
        missing = "、".join(provider["missing"]) or "搜索配置"
        raise HTTPException(
            status_code=503,
            detail=f"搜索数据源未配置（缺少 {missing}），请先配置后再试",
        )

    keywords = (
        settings_service.parse_keywords(",".join(payload.keywords)) if payload.keywords else None
    )
    if payload.keywords is not None and not keywords:
        raise HTTPException(status_code=400, detail="关键词不能为空")

    try:
        window = resolve_window(payload.time_range, payload.start_date, payload.end_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    audiences = ["teacher", "student"] if payload.audience == "both" else [payload.audience]
    return schedule_background_runs(db, audiences, trigger="manual", keywords=keywords, window=window)


@router.get("/runs", response_model=List[AutoSearchRunOut])
def list_auto_search_runs(
    audience: Optional[str] = Query(None, description="teacher / student"),
    status: Optional[str] = Query(None, description="queued/running/success/failed/skipped"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """查询比赛推荐执行批次记录。"""
    query = db.query(AutoSearchRun)
    if audience in settings_service.AUDIENCES:
        query = query.filter(AutoSearchRun.audience == audience)
    if status:
        query = query.filter(AutoSearchRun.status == status)
    return query.order_by(AutoSearchRun.id.desc()).limit(limit).all()
