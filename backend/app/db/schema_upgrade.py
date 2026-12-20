"""Lightweight startup schema upgrade.

`Base.metadata.create_all()` 只会新建表，不会给已存在的表补列。自动搜索模块给
recommended_competitions 增加了若干列，教师赛事/学生赛事记录增加了赛道名称与
最终成绩（预赛/决赛），这里在启动时做一次幂等补齐，兼容 SQLite 与 PostgreSQL，
避免升级后必须手工执行迁移脚本。
"""
import logging
from typing import List

from sqlalchemy import inspect, text

from app.db.session import engine


logger = logging.getLogger(__name__)

RECOMMENDED_COMPETITION_INDEXES = (
    ("ix_recommended_competitions_audience", "audience"),
    ("ix_recommended_competitions_keyword", "keyword"),
    ("ix_recommended_competitions_url_hash", "url_hash"),
    ("ix_recommended_competitions_competition_id", "competition_id"),
)

# 教师赛事 / 学生赛事记录新增列（均可空文本）
COMPETITION_RECORD_COLUMNS = {
    "teacher_competitions": {
        "track_name": "VARCHAR(100)",
        "preliminary_result": "VARCHAR(100)",
        "final_result": "VARCHAR(100)",
        "final_rank": "VARCHAR(100)",
    },
    "student_competitions": {
        "track_name": "VARCHAR(100)",
        "preliminary_result": "VARCHAR(100)",
        "final_result": "VARCHAR(100)",
    },
}

# 学生档案新增列：在校状态，历史学生默认「在校」
STUDENT_COLUMNS = {
    "enrollment_status": "VARCHAR(20) NOT NULL DEFAULT '在校'",
}

# 备选赛事新增列：转入优选赛事后的关联记录 ID
COMPETITION_LIBRARY_COLUMNS = {
    "recommended_id": "INTEGER",
}

# 比赛库归属列：历史数据默认 both，避免升级后从教师/学生列表消失
COMPETITION_COLUMNS = {
    "audience": "VARCHAR(20) NOT NULL DEFAULT 'both'",
    # 比赛形式：可留空、允许较长文本
    "preliminary_format": "TEXT",
    "final_format": "TEXT",
    # 奖项设置：比赛本身设了哪些奖，属于比赛信息，可留空
    "award_setup": "TEXT",
    # 来源标记：优选赛事 / 备选赛事 / 手工录入，便于追溯转入路径
    "source": "VARCHAR(30)",
}


def _recommended_competition_columns() -> dict:
    # 布尔默认值在 SQLite 与 PostgreSQL 下写法不同
    bool_default = "0" if engine.dialect.name == "sqlite" else "FALSE"
    return {
        "audience": "VARCHAR(20) NOT NULL DEFAULT 'teacher'",
        "keyword": "VARCHAR(100)",
        "provider": "VARCHAR(30)",
        "url_hash": "VARCHAR(64)",
        "last_seen_at": "TIMESTAMP",
        "is_promoted": f"BOOLEAN NOT NULL DEFAULT {bool_default}",
        "competition_id": "INTEGER REFERENCES competitions (id) ON DELETE SET NULL",
        # 规则研判字段
        "suitability": "VARCHAR(20)",
        "track_info": "VARCHAR(100)",
        "edition": "VARCHAR(30)",
        "edition_year": "INTEGER",
        "audience_fit": "VARCHAR(30)",
        "is_past_reference": f"BOOLEAN NOT NULL DEFAULT {bool_default}",
        "assessment_basis": "TEXT",
    }


def _reference_project_columns() -> dict:
    # 关注指数：0 未关注，1-3 星；历史数据默认未关注
    bool_default = "0" if engine.dialect.name == "sqlite" else "FALSE"
    return {
        "attention_level": "INTEGER NOT NULL DEFAULT 0",
        "is_favorite": f"BOOLEAN NOT NULL DEFAULT {bool_default}",
        "favorited_at": "TIMESTAMP",
    }


def _existing_columns(table: str) -> set:
    return {col["name"] for col in inspect(engine).get_columns(table)}


def _ensure_table_columns(conn, table: str, columns: dict, existing: set, added: List[str]) -> None:
    for name, ddl in columns.items():
        if name in existing:
            continue
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
        added.append(f"{table}.{name}")


def ensure_schema() -> List[str]:
    """Add missing columns/indexes. Returns the list of added column names."""
    tables = set(inspect(engine).get_table_names())
    added: List[str] = []

    if "recommended_competitions" in tables:
        existing_columns = _existing_columns("recommended_competitions")
        with engine.begin() as conn:
            _ensure_table_columns(
                conn,
                "recommended_competitions",
                _recommended_competition_columns(),
                existing_columns,
                added,
            )
            for index_name, column in RECOMMENDED_COMPETITION_INDEXES:
                if column not in existing_columns:
                    continue
                try:
                    conn.execute(
                        text(
                            f"CREATE INDEX IF NOT EXISTS {index_name} "
                            f"ON recommended_competitions ({column})"
                        )
                    )
                except Exception as exc:  # 索引已存在或方言不支持时忽略
                    logger.debug("Skip creating index %s: %s", index_name, exc)

    if "competition_library" in tables:
        existing_columns = _existing_columns("competition_library")
        with engine.begin() as conn:
            _ensure_table_columns(
                conn,
                "competition_library",
                COMPETITION_LIBRARY_COLUMNS,
                existing_columns,
                added,
            )
            try:
                conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_competition_library_recommended_id "
                        "ON competition_library (recommended_id)"
                    )
                )
            except Exception as exc:  # 索引已存在或方言不支持时忽略
                logger.debug("Skip creating library recommended index: %s", exc)

    record_tables = {
        table: _existing_columns(table)
        for table in COMPETITION_RECORD_COLUMNS
        if table in tables
    }
    if record_tables:
        with engine.begin() as conn:
            for table, existing in record_tables.items():
                _ensure_table_columns(conn, table, COMPETITION_RECORD_COLUMNS[table], existing, added)

    if "competitions" in tables:
        with engine.begin() as conn:
            _ensure_table_columns(
                conn, "competitions", COMPETITION_COLUMNS, _existing_columns("competitions"), added
            )
        # 首次补列时，按已转入的推荐记录回填归属，修正学生赛道落到教师侧的历史数据
        if "competitions.audience" in added:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE competitions SET audience = COALESCE(("
                        "SELECT r.audience FROM recommended_competitions r "
                        "WHERE r.competition_id = competitions.id "
                        "AND r.audience IN ('teacher', 'student') LIMIT 1"
                        "), audience)"
                    )
                )
        # 来源标记：先按优选赛事转入关系回填，其余历史记录视为手工录入
        if "competitions.source" in added:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE competitions SET source = '优选赛事' WHERE source IS NULL AND EXISTS ("
                        "SELECT 1 FROM recommended_competitions r "
                        "WHERE r.competition_id = competitions.id"
                        ")"
                    )
                )
                conn.execute(
                    text("UPDATE competitions SET source = '手工录入' WHERE source IS NULL")
                )

    if "reference_projects" in tables:
        with engine.begin() as conn:
            _ensure_table_columns(
                conn,
                "reference_projects",
                _reference_project_columns(),
                _existing_columns("reference_projects"),
                added,
            )
        # 补列后把历史「已收藏」平移为 1 星关注，保证旧数据语义不变；同名列已存在时不会重复执行
        if "reference_projects.attention_level" in added:
            true_literal = "1" if engine.dialect.name == "sqlite" else "TRUE"
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE reference_projects SET attention_level = 1 "
                        f"WHERE is_favorite = {true_literal} AND attention_level = 0"
                    )
                )
        with engine.begin() as conn:
            try:
                conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_reference_projects_attention_level "
                        "ON reference_projects (attention_level)"
                    )
                )
            except Exception as exc:  # 索引已存在或方言不支持时忽略
                logger.debug("Skip creating reference attention index: %s", exc)

    if "students" in tables:
        with engine.begin() as conn:
            _ensure_table_columns(
                conn, "students", STUDENT_COLUMNS, _existing_columns("students"), added
            )
        # 补列后统一把空值回填为「在校」，兼容历史数据
        if "students.enrollment_status" in added:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE students SET enrollment_status = '在校' "
                        "WHERE enrollment_status IS NULL OR TRIM(enrollment_status) = ''"
                    )
                )

    if added:
        logger.info("Schema upgraded, added columns: %s", ", ".join(added))
    return added
