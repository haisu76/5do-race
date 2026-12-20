"""Application configuration loaded from environment variables."""
import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "竞赛项目管理平台"
    DEBUG: bool = False
    API_PREFIX: str = "/api"

    # Security
    SECRET_KEY: str = "change-me"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Database
    # 默认 SQLite 路径，方便本地无 PostgreSQL 时启动；生产环境请改为 PostgreSQL URL
    DATABASE_URL: str = "sqlite:///./competition.db"

    # CORS
    CORS_ORIGINS: str = "*"

    # Initial admin
    INITIAL_ADMIN_USERNAME: str = "admin"
    INITIAL_ADMIN_PASSWORD: str = "admin123"
    INITIAL_ADMIN_NAME: str = "系统管理员"
    INITIAL_ADMIN_EMAIL: str = "admin@example.com"

    # 访问控制：平台部署在 nginx 之后时，用 X-Forwarded-For / X-Real-IP 取真实来源 IP
    TRUST_PROXY_HEADERS: bool = True
    # 白名单配置缓存时间（秒），避免每个请求都查库
    IP_WHITELIST_CACHE_SECONDS: float = 2.0

    # 数据备份：持久化目录（docker-compose 中挂载为数据卷）
    BACKUP_DIR: str = "./backups"
    BACKUP_TIMEZONE: str = "Asia/Shanghai"

    # Competition search / auto search module
    # provider 可选值：searxng | tavily | serpapi | bocha | generic | mock
    SEARCH_PROVIDER: str = "searxng"
    # 兼容旧开关：为 True 时强制使用示例数据（仅用于本地开发调试）
    USE_MOCK_SEARCH: bool = False
    # searxng 实例地址（如 http://searxng:8080）或 generic 搜索网关地址
    SEARCH_API_URL: str = ""
    SEARCH_API_KEY: str = ""
    SEARCH_TIMEOUT_SECONDS: float = 15.0
    SEARCH_RESULT_LIMIT: int = 10

    # Auto search scheduling defaults（系统设置中的值优先）
    AUTO_SEARCH_ENABLED: bool = False
    # realtime | daily | weekly
    AUTO_SEARCH_FREQUENCY: str = "daily"
    AUTO_SEARCH_REALTIME_INTERVAL_MINUTES: int = 10
    AUTO_SEARCH_DAILY_HOUR: int = 3
    AUTO_SEARCH_WEEKLY_DAY_OF_WEEK: str = "mon"
    AUTO_SEARCH_TIMEZONE: str = "Asia/Shanghai"
    AUTO_SEARCH_MAX_KEYWORDS: int = 10
    AUTO_SEARCH_DEFAULT_TEACHER_KEYWORDS: str = "人工智能,信创,网络安全"
    AUTO_SEARCH_DEFAULT_STUDENT_KEYWORDS: str = "人工智能,网络安全,CTF"
    # 检索意图模板：每个关键词会按这些模板各检索一次，多个模板用 || 分隔
    # 围绕「报名 / 通知 / 征集 / 启动 / 即将举办」等前瞻意图构造，避免抓到赛后新闻
    AUTO_SEARCH_TEACHER_QUERY_TEMPLATES: str = (
        "{keyword} \"教学能力大赛\" 教师 报名 {year}"
        "||{keyword} \"教学创新大赛\" 高校 通知 {year}"
        "||{keyword} \"青教赛\" 报名"
        "||{keyword} \"教师教学能力比赛\" 通知"
    )
    AUTO_SEARCH_STUDENT_QUERY_TEMPLATES: str = (
        "{keyword} \"大学生竞赛\" 报名 {year}"
        "||{keyword} \"高校\" 学生 赛道 通知 {year}"
        "||{keyword} \"挑战赛\" 大学生 报名 {next_year}"
        "||{keyword} \"征集\" 大学生 通知"
    )

    @property
    def cors_origins_list(self) -> List[str]:
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


settings = Settings()
