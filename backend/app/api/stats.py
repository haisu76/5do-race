"""Statistics / dashboard routes."""
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.competition import Competition
from app.models.teacher_competition import TeacherCompetition
from app.models.student_competition import StudentCompetition
from app.models.project import Project
from app.models.reference_project import ReferenceProject
from app.schemas.stats import AwardItem, AwardStats, DashboardStats


router = APIRouter(prefix="/stats", tags=["统计"])


def _apply_date_filter(query, model, date_filter, date_col=None):
    """统一应用日期过滤；date_col 不传时默认用 model.created_at。"""
    col = date_col if date_col is not None else model.created_at
    if date_filter.get("start"):
        query = query.filter(col >= date_filter["start"])
    if date_filter.get("end"):
        query = query.filter(col <= date_filter["end"])
    return query


def _award_counts(query, model, date_filter):
    """对某模型按 award 分组计数，返回 {award: count}（跳过空值）。"""
    q = _apply_date_filter(query, model, date_filter)
    rows = (
        q.with_entities(model.award, func.count(model.id))
        .filter(model.award.isnot(None))
        .filter(model.award != "")
        .group_by(model.award)
        .all()
    )
    return {award: cnt for award, cnt in rows}


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    date_filter = {"start": start_date, "end": end_date}

    # 基础查询
    comp_query = db.query(Competition)
    tc_query = db.query(TeacherCompetition)
    sc_query = db.query(StudentCompetition)
    proj_query = db.query(Project)
    ref_query = db.query(ReferenceProject)

    # 比赛按 preliminary_date 过滤
    comp_query = _apply_date_filter(comp_query, Competition, date_filter, Competition.preliminary_date)

    # 教师参赛 / 指导学生：按所关联比赛的 preliminary_date 过滤
    if start_date or end_date:
        tc_query = tc_query.join(Competition, Competition.id == TeacherCompetition.competition_id)
        tc_query = _apply_date_filter(tc_query, Competition, date_filter, Competition.preliminary_date)
        sc_query = sc_query.join(Competition, Competition.id == StudentCompetition.competition_id)
        sc_query = _apply_date_filter(sc_query, Competition, date_filter, Competition.preliminary_date)

    # 项目 / 参考项目按 created_at 过滤
    proj_query = _apply_date_filter(proj_query, Project, date_filter)
    ref_query = _apply_date_filter(ref_query, ReferenceProject, date_filter)

    total_competitions = comp_query.with_entities(func.count(Competition.id)).scalar() or 0
    total_teacher_competitions = tc_query.with_entities(func.count(TeacherCompetition.id)).scalar() or 0
    total_student_competitions = sc_query.with_entities(func.count(StudentCompetition.id)).scalar() or 0
    total_projects = proj_query.with_entities(func.count(Project.id)).scalar() or 0
    total_reference_projects = ref_query.with_entities(func.count(ReferenceProject.id)).scalar() or 0

    # by level - 已按时间筛选
    rows = comp_query.with_entities(Competition.level, func.count(Competition.id)).group_by(Competition.level).all()
    by_level = {lvl or "未知": cnt for lvl, cnt in rows}

    # by type - 已按时间筛选（type 现在是 JSON 数组，转成逗号分隔字符串显示）
    # PostgreSQL 的 json 类型没有相等运算符，无法直接 GROUP BY，因此在应用层聚合
    by_type = {}
    for (t,) in comp_query.with_entities(Competition.type).all():
        if t is None:
            by_type["未知"] = by_type.get("未知", 0) + 1
        elif isinstance(t, list):
            key = ", ".join(str(item) for item in t)
            by_type[key] = by_type.get(key, 0) + 1
        else:
            by_type[str(t)] = by_type.get(str(t), 0) + 1

    # by award - 改用 SQL GROUP BY 聚合，不读原始行
    by_award = {}
    tc_awards = _award_counts(tc_query, TeacherCompetition, date_filter)
    for award, cnt in tc_awards.items():
        by_award[award] = by_award.get(award, 0) + cnt
    sc_awards = _award_counts(sc_query, StudentCompetition, date_filter)
    for award, cnt in sc_awards.items():
        by_award[award] = by_award.get(award, 0) + cnt
    total_awards = sum(by_award.values())

    # recent activities - last 10 created records
    activities = []
    for c in comp_query.order_by(Competition.created_at.desc()).limit(5).all():
        activities.append({
            "type": "competition",
            "title": f"新增比赛：{c.title}",
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })
    for p in proj_query.order_by(Project.created_at.desc()).limit(5).all():
        activities.append({
            "type": "project",
            "title": f"新增项目：{p.title}",
            "created_at": p.created_at.isoformat() if p.created_at else None,
        })
    activities.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    activities = activities[:10]

    return DashboardStats(
        total_competitions=total_competitions,
        total_teacher_competitions=total_teacher_competitions,
        total_student_competitions=total_student_competitions,
        total_projects=total_projects,
        total_reference_projects=total_reference_projects,
        total_awards=total_awards,
        by_level=by_level,
        by_type=by_type,
        by_award=by_award,
        recent_activities=activities,
    )


def _award_year(record, comp: Competition):
    """获奖年份：优先取比赛时间，其次取记录创建时间。"""
    for d in (comp.preliminary_date, comp.final_date):
        if d:
            return d.year
    if record.created_at:
        return record.created_at.year
    return None


def _comp_types(comp: Competition) -> list:
    """比赛类型统一成字符串列表。"""
    raw = comp.type
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(t) for t in raw if t]
    if isinstance(raw, str):
        return [raw]
    return [str(raw)]


def _competition_title(comp: Competition) -> str:
    return (comp.title or "").strip() or "未命名比赛"


def _participant_of_teacher(record: TeacherCompetition, user: User) -> str:
    parts = [user.name or user.username or "未命名教师"]
    if record.team_name:
        parts.append(f"（{record.team_name}）")
    return "".join(parts)


def _participant_of_student(record: StudentCompetition) -> str:
    team = (record.team_name or "").strip()
    members = [m.name for m in record.members if m.name]
    if team and members:
        return f"{team}（{'、'.join(members)}）"
    if team:
        return team
    if members:
        return "、".join(members)
    return "未填写参赛人"


@router.get("/awards", response_model=AwardStats)
def award_stats(
    competition_id: Optional[int] = Query(None, description="按比赛过滤"),
    level: Optional[str] = Query(None, description="按比赛级别过滤"),
    type: Optional[str] = Query(None, description="按比赛类型过滤"),
    year: Optional[int] = Query(None, description="按获奖年份过滤"),
    audience: Optional[str] = Query(None, description="按受众过滤：teacher/student"),
    award: Optional[str] = Query(None, description="按获奖等级过滤"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获奖情况统计：只统计已填写获奖等级的参赛 / 指导记录。"""
    is_admin = current_user.role == "admin"

    tc_query = (
        db.query(TeacherCompetition, User, Competition)
        .join(User, User.id == TeacherCompetition.user_id)
        .join(Competition, Competition.id == TeacherCompetition.competition_id)
    )
    sc_query = (
        db.query(StudentCompetition, User, Competition)
        .join(User, User.id == StudentCompetition.teacher_id)
        .join(Competition, Competition.id == StudentCompetition.competition_id)
    )
    # 权限：教师只看与自己相关的记录，管理员看全部
    if not is_admin:
        tc_query = tc_query.filter(TeacherCompetition.user_id == current_user.id)
        sc_query = sc_query.filter(StudentCompetition.teacher_id == current_user.id)

    all_items: List[AwardItem] = []
    for record, user, comp in tc_query.all():
        award_name = (record.award or "").strip()
        if not award_name:
            continue
        all_items.append(AwardItem(
            record_id=record.id,
            audience="教师",
            competition_id=comp.id,
            competition_title=_competition_title(comp),
            level=comp.level or "未分级",
            type=_comp_types(comp),
            year=_award_year(record, comp),
            award=award_name,
            participant=_participant_of_teacher(record, user),
            team_name=record.team_name,
            teacher_name=user.name,
        ))
    for record, user, comp in sc_query.all():
        award_name = (record.award or "").strip()
        if not award_name:
            continue
        all_items.append(AwardItem(
            record_id=record.id,
            audience="学生",
            competition_id=comp.id,
            competition_title=_competition_title(comp),
            level=comp.level or "未分级",
            type=_comp_types(comp),
            year=_award_year(record, comp),
            award=award_name,
            participant=_participant_of_student(record),
            team_name=record.team_name,
            teacher_name=user.name,
        ))

    # 筛选条候选项取自权限范围内的全量数据，避免选项被当前筛选裁剪
    available_years = sorted({i.year for i in all_items if i.year}, reverse=True)
    available_awards = sorted({i.award for i in all_items})

    items = all_items
    if audience in ("teacher", "student"):
        audience_label = "教师" if audience == "teacher" else "学生"
        items = [i for i in items if i.audience == audience_label]
    if competition_id:
        items = [i for i in items if i.competition_id == competition_id]
    if level:
        items = [i for i in items if i.level == level]
    if type:
        items = [i for i in items if type in i.type]
    if year:
        items = [i for i in items if i.year == year]
    if award:
        items = [i for i in items if i.award == award]

    def _count_by(key) -> dict:
        counter: dict = {}
        for item in items:
            counter[key(item)] = counter.get(key(item), 0) + 1
        return counter

    by_award = _count_by(lambda i: i.award)
    by_level = _count_by(lambda i: i.level)
    by_audience = _count_by(lambda i: i.audience)
    by_year = _count_by(lambda i: i.year or 0)
    by_year.pop(0, None)  # 年份缺失的记录只进总数，不进趋势

    by_competition = _count_by(lambda i: (i.competition_id, i.competition_title))
    rank_rows = [
        {"competition_id": cid, "title": title, "count": cnt}
        for (cid, title), cnt in by_competition.items()
    ]
    rank_rows.sort(key=lambda r: (-r["count"], r["title"]))

    items.sort(key=lambda i: (i.year or 0, i.competition_title, i.award), reverse=True)

    return AwardStats(
        total_awards=len(items),
        teacher_awards=sum(1 for i in items if i.audience == "教师"),
        student_awards=sum(1 for i in items if i.audience == "学生"),
        competition_count=len({i.competition_id for i in items}),
        by_award=by_award,
        by_level=by_level,
        by_type=_count_by(lambda i: i.type[0] if i.type else "未分类"),
        by_audience=by_audience,
        by_year=[{"year": y, "count": c} for y, c in sorted(by_year.items())],
        by_competition=rank_rows,
        available_years=available_years,
        available_awards=available_awards,
        items=items,
    )