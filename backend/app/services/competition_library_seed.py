"""备选赛事种子数据导入（可重复执行）。

数据来自《面向学生的人工智能竞赛全面汇总表（2025-2026）》，
已规整为 app/data/competition_library_seed.json：
- competitions：87 条（已查证 66 + 待确认/备查 21）
- challenge_topics：2026 挑战杯赛题 143 条

去重键：赛事名称 + 年份区间；赛题：年份 + 领域 + 赛题名称。
重复执行时已存在且内容一致的记录跳过，内容有变化的记录更新。

用法：
    python -m app.services.competition_library_seed            # 正式导入
    python -m app.services.competition_library_seed --dry-run  # 只打印统计
"""
import argparse
import json
import os
from typing import Dict

from sqlalchemy.orm import Session

from app.models.competition_library import ChallengeTopic, CompetitionLibrary

SEED_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "competition_library_seed.json")

COMPETITION_FIELDS = (
    "name",
    "category",
    "organizer",
    "ai_track",
    "target_audience",
    "schedule",
    "awards",
    "notes",
    "source_urls",
    "verify_status",
    "start_year",
    "end_year",
    "sort_order",
    "source_sheet",
    "source_row",
)

TOPIC_FIELDS = ("seq", "field", "issuer", "title", "year")


def load_seed() -> dict:
    with open(SEED_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _empty_report() -> Dict[str, int]:
    return {"created": 0, "updated": 0, "skipped": 0}


def import_seed(db: Session, dry_run: bool = False) -> dict:
    seed = load_seed()
    report = {
        "source": seed.get("source"),
        "competitions": _empty_report(),
        "challenge_topics": _empty_report(),
        "total_competitions": len(seed.get("competitions", [])),
        "total_topics": len(seed.get("challenge_topics", [])),
        "dry_run": dry_run,
    }

    for payload in seed.get("competitions", []):
        key = payload["dedupe_key"]
        record = (
            db.query(CompetitionLibrary).filter(CompetitionLibrary.dedupe_key == key).first()
        )
        stats = report["competitions"]
        if record is None:
            if not dry_run:
                db.add(CompetitionLibrary(**{field: payload.get(field) for field in COMPETITION_FIELDS}, dedupe_key=key))
            stats["created"] += 1
            continue
        changed = {
            field: payload.get(field)
            for field in COMPETITION_FIELDS
            if getattr(record, field) != payload.get(field)
        }
        if changed:
            if not dry_run:
                for field, value in changed.items():
                    setattr(record, field, value)
            stats["updated"] += 1
        else:
            stats["skipped"] += 1

    for payload in seed.get("challenge_topics", []):
        key = payload["dedupe_key"]
        record = db.query(ChallengeTopic).filter(ChallengeTopic.dedupe_key == key).first()
        stats = report["challenge_topics"]
        if record is None:
            if not dry_run:
                db.add(ChallengeTopic(**{field: payload.get(field) for field in TOPIC_FIELDS}, dedupe_key=key))
            stats["created"] += 1
            continue
        changed = {
            field: payload.get(field)
            for field in TOPIC_FIELDS
            if getattr(record, field) != payload.get(field)
        }
        if changed:
            if not dry_run:
                for field, value in changed.items():
                    setattr(record, field, value)
            stats["updated"] += 1
        else:
            stats["skipped"] += 1

    if dry_run:
        db.rollback()
    else:
        db.commit()

    report["db_competitions"] = db.query(CompetitionLibrary).count()
    report["db_topics"] = db.query(ChallengeTopic).count()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="导入备选赛事种子数据（可重复执行）")
    parser.add_argument("--dry-run", action="store_true", help="只统计差异，不写库")
    args = parser.parse_args()

    from app.db.base import Base
    from app.db.session import SessionLocal, engine

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        report = import_seed(db, dry_run=args.dry_run)
    finally:
        db.close()

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
