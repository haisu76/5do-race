"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, competitions, projects, reference_projects, stats, student_competitions, students, teacher_competitions, teacher_profiles, users, recommended_competitions, auto_search, ai_import
from app.api import backups, ip_whitelist, operation_logs
from app.api import competition_library
from app.api.settings import router as settings_router
from app.core.config import settings
from app.core.middleware import IPWhitelistMiddleware, OperationLogMiddleware
from app.core.security import hash_password
from app.db.base import Base
from app.db.schema_upgrade import ensure_schema
from app.db.session import SessionLocal, engine
from app.models import User  # 同时触发所有模型注册
from app import models  # noqa: F401  确保所有模型被 SQLAlchemy 注册
from app.services import settings_service
from app.services.auto_search_scheduler import auto_search_scheduler
from app.services.backup_scheduler import backup_scheduler


logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def init_db() -> None:
    """Create all tables on startup (for MVP simplicity)."""
    try:
        Base.metadata.create_all(bind=engine)
        ensure_schema()
        logger.info("Database tables ensured.")
    except Exception as e:
        logger.error("Failed to create tables: %s", e)


def init_default_settings() -> None:
    """Seed default system settings (including auto search options)."""
    db = SessionLocal()
    try:
        settings_service.ensure_default_settings(db)
    except Exception as e:
        logger.error("Failed to init default settings: %s", e)
        db.rollback()
    finally:
        db.close()


def init_default_admin() -> None:
    """Create the initial admin user if no users exist."""
    db = SessionLocal()
    try:
        exists = db.query(User).filter(User.username == settings.INITIAL_ADMIN_USERNAME).first()
        if exists:
            return
        admin = User(
            username=settings.INITIAL_ADMIN_USERNAME,
            password_hash=hash_password(settings.INITIAL_ADMIN_PASSWORD),
            name=settings.INITIAL_ADMIN_NAME,
            role="admin",
            email=settings.INITIAL_ADMIN_EMAIL,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        logger.info("Initial admin user '%s' created.", settings.INITIAL_ADMIN_USERNAME)
    except Exception as e:
        logger.error("Failed to init default admin: %s", e)
        db.rollback()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    init_default_admin()
    init_default_settings()
    auto_search_scheduler.start()
    backup_scheduler.start()
    try:
        yield
    finally:
        backup_scheduler.shutdown()
        auto_search_scheduler.shutdown()


app = FastAPI(
    title=settings.APP_NAME,
    description="高校教师团队竞赛项目管理平台",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注意：后添加的中间件在最外层。先加操作日志，再加白名单，
# 保证被白名单拒绝的请求不会写入操作日志。
app.add_middleware(OperationLogMiddleware)
app.add_middleware(IPWhitelistMiddleware)


@app.get("/health")
def health():
    return {"status": "ok"}


prefix = settings.API_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(users.router, prefix=prefix)
app.include_router(competitions.router, prefix=prefix)
app.include_router(teacher_competitions.router, prefix=prefix)
app.include_router(student_competitions.router, prefix=prefix)
app.include_router(students.router, prefix=prefix)
app.include_router(teacher_profiles.router, prefix=prefix)
app.include_router(projects.router, prefix=prefix)
app.include_router(reference_projects.router, prefix=prefix)
app.include_router(stats.router, prefix=prefix)
app.include_router(recommended_competitions.router, prefix=prefix)
app.include_router(competition_library.router, prefix=prefix)
app.include_router(auto_search.router, prefix=prefix)
app.include_router(ai_import.router, prefix=prefix)
app.include_router(settings_router, prefix=prefix)
app.include_router(ip_whitelist.router, prefix=prefix)
app.include_router(backups.router, prefix=prefix)
app.include_router(operation_logs.router, prefix=prefix)
