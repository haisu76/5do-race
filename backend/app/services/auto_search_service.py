"""Automatic competition search orchestration.

职责：
- 解析/合并系统设置中的关键词（教师、学生各一套）
- 调用搜索 provider 抓取比赛信息
- 去重、落地存储到 recommended_competitions，并记录每次执行批次
- 提供手动触发（后台任务）与定时触发的统一入口
"""
import asyncio
import hashlib
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.auto_search_run import AutoSearchRun
from app.models.recommended_competition import RecommendedCompetition
from app.services import settings_service
from app.services.competition_assessment import (
    assess_item,
    competition_key,
    is_obviously_unsuitable,
)
from app.services.competition_search_service import (
    SearchServiceError,
    enrich_item_details,
    get_search_service,
    provider_status,
)
from app.services.search_time_filter import (
    filter_items,
    filter_upcoming_items,
    has_prospective_signal,
    parse_date,
    rejection_reason,
)


logger = logging.getLogger(__name__)

TRACKING_QUERY_KEYS = {
    "from",
    "spm",
    "share_source",
    "share_token",
    "scene",
    "srcid",
    "ref",
    "refer",
}

_ACTIVE_AUDIENCES: Set[str] = set()
_BACKGROUND_TASKS: Set[asyncio.Task] = set()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def close_search_service(service) -> None:
    close = getattr(service, "aclose", None)
    if close is None:
        return
    try:
        await close()
    except Exception:  # 关闭失败不影响批次结果
        logger.debug("Failed to close search service", exc_info=True)


def normalize_audience(value: Optional[str]) -> str:
    return "student" if (value or "").strip().lower() == "student" else "teacher"


def build_queries(keyword: str, audience: str) -> List[str]:
    """按检索意图模板为一关键词生成多条查询串（报名/通知/征集/启动/即将举办）。"""
    templates = (
        settings.AUTO_SEARCH_STUDENT_QUERY_TEMPLATES
        if audience == "student"
        else settings.AUTO_SEARCH_TEACHER_QUERY_TEMPLATES
    )
    templates = (templates or "").split("||")
    queries = []
    year = datetime.now().year
    for template in templates:
        template = template.strip()
        if not template:
            continue
        try:
            queries.append(template.format(keyword=keyword, year=year, next_year=year + 1))
        except (KeyError, IndexError, ValueError):
            queries.append(keyword)
    # 多组短查询聚合去重
    unique: List[str] = []
    seen: set = set()
    for query in queries:
        if query not in seen:
            seen.add(query)
            unique.append(query)
    return unique or [keyword]


def normalize_url(url: Optional[str]) -> str:
    """Normalize a URL for de-duplication (drop scheme, www, tracking params, fragment)."""
    if not url:
        return ""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return url.strip().lower()

    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parts.path.rstrip("/")
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in TRACKING_QUERY_KEYS
    ]
    normalized = f"{netloc}{path}"
    if query:
        normalized = f"{normalized}?{urlencode(sorted(query))}"
    return normalized.lower()


def result_fingerprint(audience: str, item: Dict[str, Any]) -> str:
    """Stable hash used to dedupe results (same competition can exist per audience)."""
    url_key = normalize_url(item.get("official_url"))
    if url_key:
        base = url_key
    else:
        base = " ".join(
            str(part).strip().lower()
            for part in (item.get("title"), item.get("organizer"))
            if part
        )
    return hashlib.sha256(f"{audience}|{base}".encode("utf-8")).hexdigest()


def create_run_record(
    db: Session,
    audience: str,
    trigger: str,
    frequency: Optional[str] = None,
    keywords: Optional[Sequence[str]] = None,
    status: str = "queued",
    error: Optional[str] = None,
) -> AutoSearchRun:
    run = AutoSearchRun(
        audience=audience,
        trigger=trigger,
        frequency=frequency,
        provider=provider_status()["provider"],
        keywords=",".join(keywords) if keywords else None,
        status=status,
        error=error,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def persist_item(
    db: Session,
    item: Dict[str, Any],
    audience: str,
    keyword: str,
    provider: Optional[str],
) -> str:
    """Persist a normalized search result. Returns saved/duplicated/ignored."""
    title = (item.get("title") or "").strip()[:200]
    if not title:
        return "ignored"

    audience = normalize_audience(audience)

    # 规则研判：明显不适合高校的（如中小学/幼儿园/企业职工组）直接丢弃
    assessment = assess_item(item, audience=audience)
    if is_obviously_unsuitable(assessment):
        return "ignored"
    item.update(assessment)

    fingerprint = result_fingerprint(audience, item)

    existing = (
        db.query(RecommendedCompetition)
        .filter(RecommendedCompetition.url_hash == fingerprint)
        .first()
    )
    if existing is None:
        existing = (
            db.query(RecommendedCompetition)
            .filter(
                RecommendedCompetition.title == title,
                RecommendedCompetition.audience == audience,
            )
            .first()
        )

    if existing is not None:
        _merge_into(existing, item, audience, keyword, fingerprint)
        return "duplicated"

    record = RecommendedCompetition(
        title=title,
        organizer=(item.get("organizer") or None),
        level=(item.get("level") or None),
        type=(item.get("type") or None),
        deadline=(item.get("deadline") or None),
        description=(item.get("description") or None),
        official_url=(item.get("official_url") or None),
        source=(item.get("source") or None),
        audience=audience,
        keyword=(keyword or None),
        provider=provider,
        url_hash=fingerprint,
        is_read=False,
        last_seen_at=_utcnow(),
        suitability=assessment["suitability"],
        track_info=assessment["track_info"],
        edition=assessment["edition"],
        edition_year=assessment["edition_year"],
        audience_fit=assessment["audience_fit"],
        is_past_reference=assessment["is_past_reference"],
        assessment_basis=assessment["assessment_basis"],
    )
    db.add(record)
    db.flush()
    return "saved"


def _merge_into(
    record: RecommendedCompetition,
    item: Dict[str, Any],
    audience: str,
    keyword: str,
    fingerprint: str,
) -> None:
    """Refresh an existing record without overwriting manually edited/read state."""
    record.last_seen_at = _utcnow()
    for field in ("organizer", "level", "type", "deadline", "description", "official_url", "source"):
        if not getattr(record, field) and item.get(field):
            setattr(record, field, item[field])
    if not record.keyword and keyword:
        record.keyword = keyword
    if not record.url_hash:
        record.url_hash = fingerprint
    if not record.audience:
        record.audience = audience
    # 研判结果是规则推导值，每次抓取都刷新
    record.suitability = item.get("suitability") or record.suitability
    record.track_info = item.get("track_info") or record.track_info
    record.edition = item.get("edition") or record.edition
    record.edition_year = item.get("edition_year") or record.edition_year
    record.audience_fit = item.get("audience_fit") or record.audience_fit
    record.is_past_reference = bool(item.get("is_past_reference", record.is_past_reference))
    record.assessment_basis = item.get("assessment_basis") or record.assessment_basis


def assess_items(items: List[Dict[str, Any]], audience: str) -> Tuple[List[Dict[str, Any]], int]:
    """给每条结果打研判字段，返回（保留条目, 丢弃的不适合条数）。"""
    kept: List[Dict[str, Any]] = []
    unsuitable = 0
    for item in items:
        assessment = assess_item(item, audience=audience)
        if is_obviously_unsuitable(assessment):
            unsuitable += 1
            continue
        item.update(assessment)
        kept.append(item)
    return kept, unsuitable


_COMPETITION_TITLE_WORDS = ("大赛", "竞赛", "比赛", "挑战赛", "赛事", "赛项")
_NON_INFO_TITLE_WORDS = ("平台", "靶场", "社区", "官网首页", "首页", "博客", "论坛", "题库")


def _is_competition_title(title: str) -> bool:
    return any(word in (title or "") for word in _COMPETITION_TITLE_WORDS)


def assess_and_screen(
    items: List[Dict[str, Any]],
    audience: str,
    today: Optional[date] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """研判 + 可参赛性筛选。

    与旧的「过期即丢弃」不同：过去一年内举办过的比赛允许入库，但标记为往届参考；
    更早的、赛后报道、明显不适合高校的仍丢弃。
    """
    today = today or date.today()
    kept: List[Dict[str, Any]] = []
    dropped: Dict[str, int] = {}

    def drop(reason: str) -> None:
        dropped[reason] = dropped.get(reason, 0) + 1

    for item in items:
        assessment = assess_item(item, audience=audience, today=today)
        if is_obviously_unsuitable(assessment):
            drop("unsuitable")
            continue
        item.update(assessment)

        reason = rejection_reason(item, today=today)
        if reason is None:
            kept.append(item)
            continue

        if reason in ("deadline_expired", "event_passed"):
            expired_date = parse_date(item.get("deadline")) or parse_date(item.get("date"))
            edition_year = assessment.get("edition_year")
            within_last_year = bool(expired_date and expired_date >= today - timedelta(days=365))
            recent_edition = bool(edition_year and edition_year >= today.year - 1)
            if within_last_year or recent_edition:
                item["is_past_reference"] = True
                item["assessment_basis"] = (
                    f"{assessment['assessment_basis']}；时间已过，按往届参考入库"
                )[:1000]
                kept.append(item)
                continue
            drop(reason)
            continue

        # 没有日期但能明确届次/赛事名（如「2025年第八届XX竞赛」）也作为往届参考保留
        if reason == "no_date_no_signal":
            edition_year = assessment.get("edition_year")
            text = f"{item.get('title') or ''} {item.get('description') or ''}"
            title = item.get("title") or ""
            if (
                edition_year
                and today.year - 1 <= edition_year <= today.year
                and _is_competition_title(title)
                and has_prospective_signal(text)
                and not any(word in title for word in _NON_INFO_TITLE_WORDS)
            ):
                if edition_year < today.year:
                    item["is_past_reference"] = True
                kept.append(item)
                continue

        drop(reason)
    return kept, dropped


async def attach_latest_editions(
    service,
    items: List[Dict[str, Any]],
    audience: str,
) -> List[Dict[str, Any]]:
    """对往届参考条目，按赛事名补搜今年/明年一届，命中则作为主条目一起入库。"""
    year = date.today().year
    targets: List[str] = []
    for item in items:
        if not item.get("is_past_reference"):
            continue
        key = competition_key(item.get("title") or "")
        if len(key) < 6 or key in targets:
            continue
        targets.append(key)
        if len(targets) >= 2:  # 控制额外请求量
            break
    if not targets:
        return items

    known_urls = {str(item.get("official_url") or "").strip().lower() for item in items}
    for key in targets:
        try:
            batch = await service.search(
                key,
                limit=settings.SEARCH_RESULT_LIMIT,
                query=f"{key} {year} 报名 通知",
            )
        except Exception as exc:  # 补搜失败不影响主流程
            logger.info("Latest edition lookup failed (query=%s): %s", key, exc)
            continue
        batch, _ = filter_upcoming_items(batch)
        batch, _ = assess_items(batch, audience)
        for extra in batch:
            url = str(extra.get("official_url") or "").strip().lower()
            if url and url in known_urls:
                continue
            if competition_key(extra.get("title") or "") != key:
                continue
            edition_year = extra.get("edition_year")
            if not edition_year or edition_year < year:
                continue
            known_urls.add(url)
            items.append(extra)
    return items


async def _execute(
    db: Session,
    run: AutoSearchRun,
    keywords: List[str],
    window: Optional[Tuple[date, date]] = None,
) -> None:
    """Run one search batch for an audience. Always finalizes the run record."""
    audience = normalize_audience(run.audience)

    # 事件循环单线程执行，检查与占用之间没有 await，可视为原子操作
    if audience in _ACTIVE_AUDIENCES:
        run.status = "skipped"
        run.error = "上一次搜索仍在进行，本次跳过"
        run.finished_at = _utcnow()
        db.commit()
        return
    _ACTIVE_AUDIENCES.add(audience)

    run.status = "running"
    run.started_at = _utcnow()
    if keywords:
        run.keywords = ",".join(keywords)
    db.commit()

    errors: List[str] = []
    found = saved = duplicated = 0
    degraded_batches: List[Dict[str, Any]] = []
    raw_total = 0
    service = None

    try:
        service = get_search_service()
        run.provider = getattr(service, "provider_name", run.provider)
        if not keywords:
            raise SearchServiceError("未配置搜索关键词，请先在系统设置中配置")

        for keyword in keywords[: settings.AUTO_SEARCH_MAX_KEYWORDS]:
            items: List[Dict[str, Any]] = []
            seen: set = set()
            failures: List[str] = []
            for query in build_queries(keyword, audience):
                try:
                    if hasattr(service, "search_batch"):
                        batch, diagnostics = await service.search_batch(
                            keyword,
                            limit=settings.SEARCH_RESULT_LIMIT,
                            query=query,
                        )
                    else:
                        batch = await service.search(
                            keyword,
                            limit=settings.SEARCH_RESULT_LIMIT,
                            query=query,
                        )
                        diagnostics = {}
                except Exception as exc:  # 单条查询失败不影响其他查询
                    logger.warning(
                        "Auto search failed (audience=%s, keyword=%s, query=%s): %s",
                        audience,
                        keyword,
                        query,
                        exc,
                    )
                    failures.append(str(exc))
                    continue

                batch_raw = int(diagnostics.get("raw") or 0)
                raw_total += batch_raw
                if batch_raw > 0 and not batch:
                    # 引擎有返回但全部被相关性/噪声过滤：留下可追踪日志
                    logger.warning(
                        "Auto search raw>0 but normalized=0 (audience=%s, keyword=%s, query=%s, raw=%s, degraded=%s, reason=%s)",
                        audience,
                        keyword,
                        query,
                        batch_raw,
                        diagnostics.get("degraded"),
                        diagnostics.get("reason") or "-",
                    )
                if diagnostics.get("degraded"):
                    degraded_batches.append(diagnostics)
                    logger.warning(
                        "Search engine degraded (audience=%s, keyword=%s, query=%s): %s",
                        audience,
                        keyword,
                        query,
                        diagnostics.get("reason"),
                    )

                for item in batch:
                    key = normalize_url(item.get("official_url")) or (item.get("title") or "").strip().lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    items.append(item)

            if failures and not items:  # 该关键词全部查询都失败才算失败
                errors.append(f"{keyword}: {failures[0]}")
                continue

            # 研判 + 筛选：丢弃赛后/明显不适合的；过去一年内的过期比赛标记为往届参考
            items, dropped = assess_and_screen(items, audience)
            # 详情页补全报名截止/级别/主办方（只补空字段），再按补全后的日期复核一次
            await enrich_item_details(items)
            items, dropped_after_enrich = assess_and_screen(items, audience)
            for reason, count in dropped_after_enrich.items():
                dropped[reason] = dropped.get(reason, 0) + count

            # 往届条目：尽力找今年/明年的最新一届作为主条目
            items = await attach_latest_editions(service, items, audience)

            if dropped:
                logger.info(
                    "Auto search filter (audience=%s, keyword=%s): dropped=%s",
                    audience,
                    keyword,
                    dropped,
                )

            # 按时间范围过滤（报名截止时间优先，无截止时间时用比赛日期）
            items = filter_items(items, window)

            for item in items:
                found += 1
                outcome = persist_item(db, item, audience=audience, keyword=keyword, provider=run.provider)
                if outcome == "saved":
                    saved += 1
                elif outcome == "duplicated":
                    duplicated += 1
            db.commit()

        # 全部关键词都失败才算失败；有结果但部分关键词失败仍记为成功（error 保留明细）
        if errors and not found:
            run.status = "failed"
        elif not found and degraded_batches:
            run.status = "engine_degraded"
            errors.append(
                f"搜索引擎疑似降级：{len(degraded_batches)} 组查询原始返回 {raw_total} 条，"
                "但没有一条与查询相关（多为百科/词典/日历/测速等首词结果）"
            )
        else:
            run.status = "success"
            if degraded_batches:
                logger.warning(
                    "Auto search partially degraded (audience=%s): %s 组查询疑似引擎降级",
                    audience,
                    len(degraded_batches),
                )
    except Exception as exc:
        logger.exception("Auto search batch failed (audience=%s): %s", audience, exc)
        db.rollback()
        run.status = "failed"
        errors.append(str(exc))
    finally:
        await close_search_service(service)
        run.total_found = found
        run.total_saved = saved
        run.total_duplicated = duplicated
        run.finished_at = _utcnow()
        if errors:
            run.error = "；".join(errors)[:2000]
        db.commit()
        settings_service.set_setting(
            db, settings_service.LAST_RUN_SETTING_KEYS[audience], run.finished_at.isoformat()
        )
        _ACTIVE_AUDIENCES.discard(audience)


async def run_auto_search(
    db: Session,
    audience: str,
    trigger: str = "manual",
    keywords: Optional[Sequence[str]] = None,
    frequency: Optional[str] = None,
    window: Optional[Tuple[date, date]] = None,
) -> AutoSearchRun:
    """Create a run record and execute it inline (used by the scheduler/tests)."""
    audience = normalize_audience(audience)
    frequency = frequency or settings_service.get_auto_search_frequency(db)
    resolved = list(keywords) if keywords else settings_service.get_auto_search_keywords(db, audience)
    run = create_run_record(db, audience, trigger, frequency, resolved, status="queued")
    await _execute(db, run, resolved, window=window)
    return run


async def run_auto_search_for_audiences(
    db: Session,
    trigger: str = "scheduled",
    audiences: Sequence[str] = ("teacher", "student"),
) -> List[AutoSearchRun]:
    """Run teacher first (primary), then student."""
    frequency = settings_service.get_auto_search_frequency(db)
    runs = []
    for audience in audiences:
        runs.append(await run_auto_search(db, audience, trigger=trigger, frequency=frequency))
    return runs


def schedule_background_runs(
    db: Session,
    audiences: Sequence[str],
    trigger: str = "manual",
    keywords: Optional[Sequence[str]] = None,
    frequency: Optional[str] = None,
    window: Optional[Tuple[date, date]] = None,
) -> List[AutoSearchRun]:
    """Create queued run records and execute them sequentially in the background.

    Audiences are executed one by one (teacher first) to avoid concurrent writes
    and to keep 教师比赛 优先。The API returns immediately; progress is visible via
    /auto-search/runs.
    """
    frequency = frequency or settings_service.get_auto_search_frequency(db)
    runs: List[AutoSearchRun] = []
    seen: Set[str] = set()
    for audience in audiences:
        audience = normalize_audience(audience)
        if audience in seen:
            continue
        seen.add(audience)
        resolved = list(keywords) if keywords else settings_service.get_auto_search_keywords(db, audience)
        runs.append(create_run_record(db, audience, trigger, frequency, resolved, status="queued"))

    task = asyncio.get_running_loop().create_task(
        execute_runs([run.id for run in runs], window=window)
    )
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)
    return runs


async def execute_runs(
    run_ids: Sequence[int],
    window: Optional[Tuple[date, date]] = None,
) -> None:
    """Execute queued runs sequentially in a single DB session."""
    db = SessionLocal()
    try:
        for run_id in run_ids:
            run = db.query(AutoSearchRun).filter(AutoSearchRun.id == run_id).first()
            if run is None:
                logger.warning("Auto search run %s not found", run_id)
                continue
            keywords = settings_service.parse_keywords(run.keywords)
            if not keywords:
                keywords = settings_service.get_auto_search_keywords(db, run.audience)
            await _execute(db, run, keywords, window=window)
    except Exception:
        logger.exception("Auto search background runs failed: %s", run_ids)
    finally:
        db.close()
