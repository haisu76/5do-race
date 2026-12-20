"""数据库备份服务。

- PostgreSQL：调用 pg_dump 导出为 SQL 并以 gzip 压缩（文件形如 competition_20261219_030000.sql.gz）
- SQLite：直接用 sqlite3 备份 API 复制库文件（文件形如 competition_20261219_030000.db）

备份文件保存在持久化目录（默认 ./backups，生产环境挂载为 /app/backups），
每次备份都会写入 backup_records，失败时记录原因并在系统设置页展示。
"""
import gzip
import logging
import os
import shutil
import sqlite3
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.models.backup_record import BackupRecord
from app.services import settings_service

logger = logging.getLogger(__name__)

# 同一时间只允许一个备份任务
_backup_lock = threading.Lock()

PG_DUMP_TIMEOUT_SECONDS = 900


class BackupError(RuntimeError):
    """备份执行失败（信息会原样展示给管理员）。"""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def backup_root() -> Path:
    root = Path(app_settings.BACKUP_DIR).expanduser()
    if not root.is_absolute():
        root = Path.cwd() / root
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def database_type() -> str:
    return make_url(app_settings.DATABASE_URL).get_backend_name()


def _timestamp_suffix() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _unique_path(root: Path, suffix: str) -> Path:
    """生成不冲突的备份文件路径（同一秒内多次备份时追加序号）。"""
    stem = f"competition_{_timestamp_suffix()}"
    candidate = root / f"{stem}{suffix}"
    index = 1
    while candidate.exists():
        candidate = root / f"{stem}_{index}{suffix}"
        index += 1
    return candidate


def _perform_sqlite_backup(dest: Path) -> str:
    database = make_url(app_settings.DATABASE_URL).database or ""
    source = database
    if source.startswith("sqlite:///"):
        source = source[len("sqlite:///") :]
    source_path = Path(source)
    if not source_path.is_absolute():
        source_path = Path.cwd() / source_path
    if not source_path.exists():
        raise BackupError(f"SQLite 数据库文件不存在：{source_path}")

    src_conn = sqlite3.connect(str(source_path))
    dst_conn = sqlite3.connect(str(dest))
    try:
        with dst_conn:
            src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return f"SQLite 数据库已复制（{source_path.name}）"


def _perform_postgres_backup(dest: Path) -> str:
    url = make_url(app_settings.DATABASE_URL)
    pg_dump = shutil.which("pg_dump")
    if not pg_dump:
        raise BackupError("服务器未安装 pg_dump（postgresql-client），无法执行 PostgreSQL 备份")

    env = os.environ.copy()
    if url.password:
        env["PGPASSWORD"] = url.password
    env.setdefault("PGCONNECT_TIMEOUT", "10")

    cmd = [
        pg_dump,
        "--host",
        url.host or "localhost",
        "--port",
        str(url.port or 5432),
        "--username",
        url.username or "postgres",
        "--no-owner",
        "--no-privileges",
        "--encoding",
        "UTF8",
        url.database or "",
    ]

    partial = dest.with_suffix(dest.suffix + ".part")
    stderr_text = ""
    try:
        with gzip.open(partial, "wb") as gz:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
            try:
                assert proc.stdout is not None
                while True:
                    chunk = proc.stdout.read(256 * 1024)
                    if not chunk:
                        break
                    gz.write(chunk)
            finally:
                stderr = proc.stderr.read() if proc.stderr is not None else b""
                stderr_text = stderr.decode("utf-8", errors="ignore").strip()
                try:
                    returncode = proc.wait(timeout=PG_DUMP_TIMEOUT_SECONDS)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    raise BackupError("pg_dump 执行超时，已终止")
        if returncode != 0:
            raise BackupError(f"pg_dump 执行失败（退出码 {returncode}）：{stderr_text[:500]}")
        partial.replace(dest)
    except BackupError:
        partial.unlink(missing_ok=True)
        raise
    except Exception as exc:
        partial.unlink(missing_ok=True)
        raise BackupError(f"PostgreSQL 备份失败：{exc}") from exc

    return "pg_dump 导出完成（gzip 压缩）"


def perform_backup_file() -> Tuple[Path, int, str, str]:
    """执行一次备份，返回 (文件路径, 文件大小, 数据库类型, 说明)。"""
    root = backup_root()
    db_type = database_type()
    if db_type == "sqlite":
        dest = _unique_path(root, ".db")
        note = _perform_sqlite_backup(dest)
    elif db_type == "postgresql":
        dest = _unique_path(root, ".sql.gz")
        note = _perform_postgres_backup(dest)
    else:
        raise BackupError(f"暂不支持的数据库类型：{db_type}")

    if not dest.exists():
        raise BackupError("备份文件未生成，请检查数据库连接与磁盘空间")
    return dest, dest.stat().st_size, db_type, note


def prune_old_backups(db: Session, keep: int) -> int:
    """只保留最近 N 份成功备份，返回删除的份数。"""
    keep = max(1, int(keep))
    rows: List[BackupRecord] = (
        db.query(BackupRecord)
        .filter(BackupRecord.status == "success")
        .order_by(BackupRecord.id.desc())
        .all()
    )
    removed = 0
    for record in rows[keep:]:
        if record.file_path:
            try:
                Path(record.file_path).unlink(missing_ok=True)
            except Exception:
                logger.warning("删除过期备份文件失败：%s", record.file_path, exc_info=True)
        db.delete(record)
        removed += 1
    if removed:
        db.commit()
    return removed


def create_backup(
    db: Session,
    trigger: str = "manual",
    operator: Optional[str] = None,
    keep: Optional[int] = None,
) -> BackupRecord:
    """执行备份并写入备份记录；失败不抛异常，而是把原因写进记录。"""
    if not _backup_lock.acquire(blocking=False):
        raise BackupError("已有备份任务正在执行，请稍后再试")

    try:
        record = BackupRecord(
            status="running",
            trigger=trigger,
            operator=operator,
            db_type=database_type(),
            started_at=_utcnow(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

        try:
            path, size, db_type, note = perform_backup_file()
            record.filename = path.name
            record.file_path = str(path)
            record.size_bytes = size
            record.db_type = db_type
            record.status = "success"
            record.message = note
            logger.info("数据库备份完成：%s（%s 字节）", path, size)
        except Exception as exc:
            record.status = "failed"
            record.message = str(exc)[:2000] or "未知错误"
            logger.exception("数据库备份失败")
        finally:
            record.finished_at = _utcnow()
            db.commit()
            db.refresh(record)

        if record.status == "success":
            if keep is None:
                keep = settings_service.get_backup_config(db)["keep"]
            try:
                prune_old_backups(db, keep)
            except Exception:
                logger.exception("清理过期备份失败")
        return record
    finally:
        _backup_lock.release()


def serialize(record: BackupRecord) -> Dict:
    return {
        "id": record.id,
        "filename": record.filename,
        "size_bytes": record.size_bytes or 0,
        "status": record.status,
        "trigger": record.trigger,
        "db_type": record.db_type,
        "operator": record.operator,
        "message": record.message,
        "started_at": record.started_at.isoformat() if record.started_at else None,
        "finished_at": record.finished_at.isoformat() if record.finished_at else None,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "downloadable": bool(
            record.status == "success" and record.file_path and Path(record.file_path).exists()
        ),
    }


def get_record_file(record: BackupRecord) -> Path:
    """返回可下载的备份文件路径（限制在备份目录内，避免路径穿越）。"""
    if record.status != "success" or not record.file_path:
        raise BackupError("该备份没有可下载的文件")
    path = Path(record.file_path).resolve()
    root = backup_root()
    if root not in path.parents and path.parent != root:
        raise BackupError("备份文件路径非法")
    if not path.exists():
        raise BackupError("备份文件已被删除或移动")
    return path


def storage_status() -> Dict:
    root = backup_root()
    try:
        usage = shutil.disk_usage(str(root))
        free = usage.free
    except Exception:
        free = None
    return {
        "backup_dir": str(root),
        "database_type": database_type(),
        "pg_dump_available": bool(shutil.which("pg_dump")),
        "free_bytes": free,
    }
