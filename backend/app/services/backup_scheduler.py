"""数据库自动备份定时任务。

每天在系统设置配置的时间（默认 03:00）执行一次备份；配置修改后调用 reload() 即时生效。
"""
import logging
import threading
from typing import Any, Dict, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import settings
from app.db.session import SessionLocal
from app.services import backup_service, settings_service

logger = logging.getLogger(__name__)

JOB_ID = "database-backup-scheduled"


class BackupScheduler:
    def __init__(self) -> None:
        self._scheduler: Optional[AsyncIOScheduler] = None
        self._lock = threading.Lock()
        self._config: Optional[Dict[str, Any]] = None

    def start(self) -> None:
        with self._lock:
            if self._scheduler is not None:
                return
            try:
                scheduler = AsyncIOScheduler(timezone=settings.BACKUP_TIMEZONE)
                scheduler.start()
            except Exception:
                logger.exception("启动数据库备份调度器失败")
                return
            self._scheduler = scheduler
        self.reload()
        logger.info("数据库备份调度器已启动（时区=%s）", settings.BACKUP_TIMEZONE)

    def shutdown(self) -> None:
        with self._lock:
            scheduler = self._scheduler
            self._scheduler = None
        if scheduler is not None:
            try:
                scheduler.shutdown(wait=False)
            except Exception:
                pass
            logger.info("数据库备份调度器已停止")

    def reload(self) -> None:
        db = SessionLocal()
        try:
            config = settings_service.get_backup_config(db)
        finally:
            db.close()
        try:
            self._apply(config)
        except Exception:
            logger.exception("应用数据库备份计划失败")

    def _apply(self, config: Dict[str, Any]) -> None:
        with self._lock:
            scheduler = self._scheduler
            if scheduler is None:
                return
            if scheduler.get_job(JOB_ID) is not None:
                scheduler.remove_job(JOB_ID)
            self._config = config
            if not config["enabled"]:
                logger.info("数据库自动备份已停用，定时任务已移除")
                return
            scheduler.add_job(
                self._run_job,
                trigger=CronTrigger(
                    hour=config["hour"],
                    minute=config["minute"],
                    timezone=settings.BACKUP_TIMEZONE,
                ),
                id=JOB_ID,
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )
            job = scheduler.get_job(JOB_ID)
            next_run = job.next_run_time.isoformat() if job and job.next_run_time else None
            logger.info(
                "数据库自动备份已排程：每天 %02d:%02d（时区 %s），下次执行 %s",
                config["hour"],
                config["minute"],
                settings.BACKUP_TIMEZONE,
                next_run,
            )

    async def _run_job(self) -> None:
        import anyio

        logger.info("定时数据库备份开始")

        def _run() -> None:
            db = SessionLocal()
            try:
                record = backup_service.create_backup(db, trigger="scheduled")
                logger.info("定时数据库备份结束：status=%s message=%s", record.status, record.message)
            finally:
                db.close()

        try:
            await anyio.to_thread.run_sync(_run)
        except Exception:
            logger.exception("定时数据库备份失败")

    def status(self) -> Dict[str, Any]:
        with self._lock:
            scheduler = self._scheduler
            job = scheduler.get_job(JOB_ID) if scheduler is not None else None
            config = self._config or {}
            return {
                "scheduler_running": bool(scheduler is not None and getattr(scheduler, "running", False)),
                "job_scheduled": job is not None,
                "next_run_at": (
                    job.next_run_time.isoformat() if job is not None and job.next_run_time else None
                ),
                "enabled": bool(config.get("enabled")),
                "hour": config.get("hour"),
                "minute": config.get("minute"),
                "keep": config.get("keep"),
                "timezone": settings.BACKUP_TIMEZONE,
            }


backup_scheduler = BackupScheduler()
