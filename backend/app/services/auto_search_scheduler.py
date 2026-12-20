"""APScheduler-based scheduler for automatic competition search.

- realtime: 每 N 分钟轮询一次（N = AUTO_SEARCH_REALTIME_INTERVAL_MINUTES）
- daily:    每天 AUTO_SEARCH_DAILY_HOUR 点执行
- weekly:   每周 AUTO_SEARCH_WEEKLY_DAY_OF_WEEK 的 AUTO_SEARCH_DAILY_HOUR 点执行

启用状态与频率来自系统设置（auto_search_enabled / auto_search_frequency），
修改配置后调用 reload() 即时生效。注意：多 worker 部署时会重复调度，请保持单 worker。
"""
import logging
import threading
from typing import Any, Dict, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.db.session import SessionLocal
from app.services import settings_service
from app.services.auto_search_service import run_auto_search_for_audiences


logger = logging.getLogger(__name__)

JOB_ID = "auto-search-scheduled"


class AutoSearchScheduler:
    def __init__(self) -> None:
        self._scheduler: Optional[AsyncIOScheduler] = None
        self._lock = threading.Lock()
        self._frequency: Optional[str] = None

    def start(self) -> None:
        with self._lock:
            if self._scheduler is not None:
                return
            try:
                scheduler = AsyncIOScheduler(timezone=settings.AUTO_SEARCH_TIMEZONE)
                scheduler.start()
            except Exception:
                logger.exception("Failed to start auto search scheduler")
                return
            self._scheduler = scheduler
        self.reload()
        logger.info("Auto search scheduler started (timezone=%s)", settings.AUTO_SEARCH_TIMEZONE)

    def shutdown(self) -> None:
        with self._lock:
            scheduler = self._scheduler
            self._scheduler = None
        if scheduler is not None:
            try:
                scheduler.shutdown(wait=False)
            except Exception:  # 已停止时忽略
                pass
            logger.info("Auto search scheduler stopped")

    def reload(self) -> None:
        """Re-read settings from DB and (re)register the scheduled job."""
        db = SessionLocal()
        try:
            enabled = settings_service.get_auto_search_enabled(db)
            frequency = settings_service.get_auto_search_frequency(db)
        finally:
            db.close()
        try:
            self._apply(enabled, frequency)
        except Exception:
            logger.exception("Failed to apply auto search schedule (frequency=%s)", frequency)

    def _apply(self, enabled: bool, frequency: str) -> None:
        with self._lock:
            scheduler = self._scheduler
            if scheduler is None:
                return
            job = scheduler.get_job(JOB_ID)
            if job is not None:
                scheduler.remove_job(JOB_ID)

            if not enabled:
                self._frequency = None
                logger.info("Auto search disabled; scheduled job removed")
                return

            scheduler.add_job(
                self._run_job,
                trigger=self._build_trigger(frequency),
                id=JOB_ID,
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=300,
            )
            self._frequency = frequency
            next_run = scheduler.get_job(JOB_ID).next_run_time
            logger.info(
                "Auto search scheduled: frequency=%s next_run=%s",
                frequency,
                next_run.isoformat() if next_run else None,
            )

    @staticmethod
    def _build_trigger(frequency: str):
        timezone = settings.AUTO_SEARCH_TIMEZONE
        hour = max(0, min(23, settings.AUTO_SEARCH_DAILY_HOUR))
        if frequency == "realtime":
            return IntervalTrigger(
                minutes=max(1, settings.AUTO_SEARCH_REALTIME_INTERVAL_MINUTES),
                timezone=timezone,
            )
        if frequency == "weekly":
            day_of_week = settings.AUTO_SEARCH_WEEKLY_DAY_OF_WEEK.strip().lower()
            if day_of_week not in {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}:
                logger.warning(
                    "Invalid AUTO_SEARCH_WEEKLY_DAY_OF_WEEK '%s', falling back to 'mon'",
                    day_of_week,
                )
                day_of_week = "mon"
            return CronTrigger(
                day_of_week=day_of_week,
                hour=hour,
                minute=0,
                timezone=timezone,
            )
        return CronTrigger(
            hour=hour,
            minute=0,
            timezone=timezone,
        )

    async def _run_job(self) -> None:
        logger.info("Scheduled auto search started")
        db = SessionLocal()
        try:
            runs = await run_auto_search_for_audiences(db, trigger="scheduled")
            logger.info(
                "Scheduled auto search finished: %s",
                [(run.audience, run.status, run.total_saved) for run in runs],
            )
        except Exception:
            logger.exception("Scheduled auto search failed")
        finally:
            db.close()

    def status(self) -> Dict[str, Any]:
        with self._lock:
            scheduler = self._scheduler
            job = scheduler.get_job(JOB_ID) if scheduler is not None else None
            return {
                "running": bool(scheduler is not None and getattr(scheduler, "running", False)),
                "job_scheduled": job is not None,
                "frequency": self._frequency,
                "next_run_at": (
                    job.next_run_time.isoformat() if job is not None and job.next_run_time else None
                ),
                "timezone": settings.AUTO_SEARCH_TIMEZONE,
                "realtime_interval_minutes": settings.AUTO_SEARCH_REALTIME_INTERVAL_MINUTES,
                "daily_hour": settings.AUTO_SEARCH_DAILY_HOUR,
                "weekly_day_of_week": settings.AUTO_SEARCH_WEEKLY_DAY_OF_WEEK,
            }


auto_search_scheduler = AutoSearchScheduler()
