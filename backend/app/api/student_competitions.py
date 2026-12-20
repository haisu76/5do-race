"""StudentCompetition (teacher guides students) routes."""
import io
import re
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.competition import Competition
from app.models.student_competition import StudentCompetition, StudentMember
from app.schemas.competition import COMPETITION_STATUSES
from app.schemas.student_competition import (
    StudentCompetitionCreate,
    StudentCompetitionImportFailure,
    StudentCompetitionImportResult,
    StudentCompetitionOut,
    StudentCompetitionUpdate,
    StudentCompetitionWithRelations,
)
from app.services.import_utils import (
    is_blank_row,
    map_columns,
    parse_import_rows,
    row_values,
)


router = APIRouter(prefix="/student-competitions", tags=["指导学生"])

# 批量导入模板表头与列别名（顺序即模板列顺序）
IMPORT_TEMPLATE_HEADERS = ["比赛名称", "队伍", "赛道", "预赛成绩", "决赛成绩", "状态", "学生成员"]
IMPORT_COLUMN_ALIASES = {
    "competition_title": ("比赛名称", "比赛", "赛事名称", "competition_title"),
    "team_name": ("队伍", "队伍名称", "队名", "team_name"),
    "track_name": ("赛道", "赛道名称", "track_name"),
    "preliminary_result": ("预赛成绩", "初赛成绩", "预赛结果", "preliminary_result"),
    "final_result": ("决赛成绩", "决赛结果", "final_result"),
    "status": ("状态", "比赛状态", "赛事状态", "status"),
    "members": ("学生成员", "学生名单", "成员", "队员", "members"),
}
IMPORT_FIELD_LABELS = {
    "competition_title": "比赛名称",
    "team_name": "队伍",
    "track_name": "赛道",
    "preliminary_result": "预赛成绩",
    "final_result": "决赛成绩",
    "status": "状态",
    "members": "学生成员",
}
IMPORT_REQUIRED_FIELDS = ("competition_title", "team_name", "members")
IMPORT_MAX_LENGTH = {
    "competition_title": 200,
    "team_name": 100,
    "track_name": 100,
    "preliminary_result": 100,
    "final_result": 100,
}
MEMBER_MAX_COUNT = 64
MEMBER_SPLIT = re.compile(r"[;；\n\r]+")
MEMBER_NO_SPLIT = re.compile(r"[:：]")
MEMBER_PAREN = re.compile(r"^(?P<name>[^（(]+)[（(](?P<no>[^）)]*)[)）]$")


def _text(value: Optional[str]) -> str:
    return (value or "").strip()


def _parse_members(text: str) -> Tuple[Optional[List[dict]], Optional[str]]:
    """解析学生成员列：成员用分号分隔，姓名与学号用冒号或括号分隔。"""
    members: List[dict] = []
    for token in MEMBER_SPLIT.split(text or ""):
        item = token.strip()
        if not item:
            continue
        name, student_no = item, ""
        paren = MEMBER_PAREN.match(item)
        if paren:
            name, student_no = paren.group("name"), paren.group("no")
        elif MEMBER_NO_SPLIT.search(item):
            name, student_no = MEMBER_NO_SPLIT.split(item, maxsplit=1)
        name = name.strip()
        student_no = student_no.strip()
        if not name:
            return None, f"学生成员「{item}」缺少姓名"
        if len(name) > 50:
            return None, f"学生成员姓名「{name}」超过 50 个字符"
        if len(student_no) > 50:
            return None, f"学生成员学号「{student_no}」超过 50 个字符"
        members.append({"name": name, "student_no": student_no or None, "role": "队员"})
    if len(members) > MEMBER_MAX_COUNT:
        return None, f"学生成员超过 {MEMBER_MAX_COUNT} 人"
    return members, None


def _validate_import_row(values: Dict[str, str]) -> Tuple[Optional[dict], Optional[str]]:
    """校验单行数据，返回 (赛事字段, 错误原因)。"""
    competition_title = _text(values.get("competition_title"))
    if not competition_title:
        return None, "比赛名称为空（必填）"

    team_name = _text(values.get("team_name"))
    if not team_name:
        return None, "队伍为空（必填）"

    record: Dict[str, object] = {"competition_title": competition_title, "team_name": team_name}
    for field in ("track_name", "preliminary_result", "final_result"):
        text = _text(values.get(field))
        if len(text) > IMPORT_MAX_LENGTH[field]:
            return None, f"{IMPORT_FIELD_LABELS[field]}超过 {IMPORT_MAX_LENGTH[field]} 个字符"
        record[field] = text or None

    status = _text(values.get("status"))
    if status and status not in COMPETITION_STATUSES:
        return None, "状态只能填：" + "、".join(COMPETITION_STATUSES)
    record["status"] = status or "待报名"

    members, error = _parse_members(values.get("members"))
    if error:
        return None, error
    if not members:
        return None, "学生成员为空（必填）"
    record["members"] = members
    return record, None


def _competition_index(db: Session) -> Dict[str, Competition]:
    """比赛名称 -> 比赛，优先学生赛道，其次通用赛道。"""
    rows = (
        db.query(Competition)
        .filter(Competition.audience.in_(("student", "both")))
        .order_by(Competition.id.asc())
        .all()
    )
    rows.sort(key=lambda comp: (comp.audience != "student", comp.id))
    index: Dict[str, Competition] = {}
    for comp in rows:
        index.setdefault(_text(comp.title), comp)
    return index


@router.get("", response_model=List[StudentCompetitionWithRelations])
def list_student_competitions(
    keyword: Optional[str] = Query(None),
    status: Optional[str] = Query(None, description="按状态过滤"),
    teacher_id: Optional[int] = Query(None),
    competition_id: Optional[int] = Query(None),
    mine: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(StudentCompetition, User, Competition).join(
        User, User.id == StudentCompetition.teacher_id
    ).join(Competition, Competition.id == StudentCompetition.competition_id)
    if mine:
        query = query.filter(StudentCompetition.teacher_id == current_user.id)
    elif teacher_id:
        query = query.filter(StudentCompetition.teacher_id == teacher_id)
    if competition_id:
        query = query.filter(StudentCompetition.competition_id == competition_id)
    if status:
        query = query.filter(StudentCompetition.status == status)
    if keyword:
        query = query.filter(
            or_(
                Competition.title.contains(keyword),
                User.name.contains(keyword),
                StudentCompetition.team_name.contains(keyword),
            )
        )
    rows = query.order_by(StudentCompetition.created_at.desc()).all()
    result = []
    for r, u, c in rows:
        item = StudentCompetitionWithRelations.model_validate(r)
        item.teacher_name = u.name
        item.competition_title = c.title
        item.competition_organizer = c.organizer
        item.competition_level = c.level
        item.competition_type = c.type
        item.competition_weight = c.weight
        item.competition_preliminary_date = c.preliminary_date
        item.competition_final_date = c.final_date
        item.competition_award_setup = c.award_setup
        result.append(item)
    return result


@router.post("", response_model=StudentCompetitionOut, status_code=201)
def create_student_competition(
    payload: StudentCompetitionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="只能以自己作为指导教师")
    if not db.query(User).filter(User.id == payload.teacher_id).first():
        raise HTTPException(status_code=404, detail="教师不存在")
    if not db.query(Competition).filter(Competition.id == payload.competition_id).first():
        raise HTTPException(status_code=404, detail="比赛不存在")

    members_data = payload.members
    record = StudentCompetition(
        teacher_id=payload.teacher_id,
        competition_id=payload.competition_id,
        team_name=payload.team_name,
        track_name=payload.track_name,
        preliminary_result=payload.preliminary_result,
        final_result=payload.final_result,
        student_count=payload.student_count or len(members_data),
        award=payload.award,
        status=payload.status or "待报名",
        notes=payload.notes,
    )
    db.add(record)
    db.flush()
    for m in members_data:
        db.add(StudentMember(
            student_competition_id=record.id,
            name=m.name,
            student_no=m.student_no,
            role=m.role,
        ))
    db.commit()
    db.refresh(record)
    return record


@router.get("/import-template")
def download_import_template(_: User = Depends(get_current_user)):
    """下载学生赛事批量导入模板（xlsx）。"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "学生赛事导入模板"
    sheet.append(IMPORT_TEMPLATE_HEADERS)
    sheet.append(["中国国际大学生创新大赛", "创新先锋队", "人工智能赛道", "85 分", "一等奖", "已完结", "张三:2023001;李四:2023002"])
    sheet.append(["全国大学生信息安全竞赛", "信安小队", "CTF 赛道", "第 3 名", "二等奖", "已报名", "王五（2022015）"])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for idx, width in enumerate((32, 18, 18, 14, 14, 10, 44), start=1):
        sheet.column_dimensions[get_column_letter(idx)].width = width
    sheet.freeze_panes = "A2"

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="student_competition_import_template.xlsx"'},
    )


@router.post("/import", response_model=StudentCompetitionImportResult)
def import_student_competitions(
    file: UploadFile = File(...),
    teacher_id: Optional[int] = Form(None, description="管理员可指定指导教师"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """批量导入学生赛事（xlsx / csv）。逐行校验，允许部分成功，失败行返回行号与原因。"""
    target_teacher_id = teacher_id or current_user.id
    if current_user.role != "admin" and target_teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="只能以自己作为指导教师")
    teacher = db.query(User).filter(User.id == target_teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="教师不存在")

    content = file.file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    header, rows = parse_import_rows(file.filename or "", content)
    col_map = map_columns(header, IMPORT_COLUMN_ALIASES, IMPORT_REQUIRED_FIELDS, IMPORT_FIELD_LABELS, IMPORT_TEMPLATE_HEADERS)
    competitions = _competition_index(db)

    existing_keys = {
        (competition_id, _text(team_name))
        for competition_id, team_name in db.query(
            StudentCompetition.competition_id, StudentCompetition.team_name
        )
        .filter(StudentCompetition.teacher_id == target_teacher_id)
        .all()
    }
    seen_rows: Dict[tuple, int] = {}
    failures: List[StudentCompetitionImportFailure] = []
    pending: List[Tuple[StudentCompetition, List[dict], Competition]] = []
    total = 0

    for row_idx, cells in rows:
        values = row_values(cells, col_map)
        if is_blank_row(values):
            continue  # 整行空值跳过，不计入导入总数
        total += 1
        display_title = _text(values.get("competition_title")) or None
        display_team = _text(values.get("team_name")) or None
        record, error = _validate_import_row(values)
        if error:
            failures.append(
                StudentCompetitionImportFailure(
                    row=row_idx, competition_title=display_title, team_name=display_team, reason=error
                )
            )
            continue

        competition = competitions.get(record["competition_title"])
        if competition is None:
            failures.append(
                StudentCompetitionImportFailure(
                    row=row_idx,
                    competition_title=display_title,
                    team_name=display_team,
                    reason=f"未找到比赛「{record['competition_title']}」，请先在比赛库录入该比赛后重试",
                )
            )
            continue

        key = (competition.id, record["team_name"])
        if key in existing_keys:
            failures.append(
                StudentCompetitionImportFailure(
                    row=row_idx,
                    competition_title=display_title,
                    team_name=display_team,
                    reason="该教师在此比赛下已有同名队伍",
                )
            )
            continue
        if key in seen_rows:
            failures.append(
                StudentCompetitionImportFailure(
                    row=row_idx,
                    competition_title=display_title,
                    team_name=display_team,
                    reason=f"与第 {seen_rows[key]} 行队伍重复",
                )
            )
            continue
        seen_rows[key] = row_idx

        members = record.pop("members")
        record.pop("competition_title")
        pending.append((
            StudentCompetition(
                teacher_id=target_teacher_id,
                competition_id=competition.id,
                student_count=len(members),
                **record,
            ),
            members,
            competition,
        ))

    if pending:
        for record, _members, _competition in pending:
            db.add(record)
        db.flush()
        for record, members, _competition in pending:
            for member in members:
                db.add(StudentMember(
                    student_competition_id=record.id,
                    name=member["name"],
                    student_no=member["student_no"],
                    role=member["role"],
                ))
        db.commit()
        for record, _members, _competition in pending:
            db.refresh(record)

    created: List[StudentCompetitionWithRelations] = []
    for record, _members, competition in pending:
        item = StudentCompetitionWithRelations.model_validate(record)
        item.teacher_name = teacher.name
        item.competition_title = competition.title
        item.competition_weight = competition.weight
        item.competition_award_setup = competition.award_setup
        created.append(item)

    return StudentCompetitionImportResult(
        total=total,
        success_count=len(created),
        failure_count=len(failures),
        created=created,
        failures=failures,
    )


@router.get("/{record_id}", response_model=StudentCompetitionOut)
def get_student_competition(
    record_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    record = db.query(StudentCompetition).filter(StudentCompetition.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    return record


@router.put("/{record_id}", response_model=StudentCompetitionOut)
def update_student_competition(
    record_id: int,
    payload: StudentCompetitionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(StudentCompetition).filter(StudentCompetition.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权修改此记录")

    data = payload.model_dump(exclude_unset=True)
    members_data = data.pop("members", None)
    for k, v in data.items():
        setattr(record, k, v)
    if members_data is not None:
        record.student_count = len(members_data) or record.student_count
        # delete old members, insert new
        for m in list(record.members):
            db.delete(m)
        db.flush()
        for m in members_data:
            db.add(StudentMember(
                student_competition_id=record.id,
                name=m["name"],
                student_no=m.get("student_no"),
                role=m.get("role", "队员"),
            ))
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", status_code=204)
def delete_student_competition(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(StudentCompetition).filter(StudentCompetition.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权删除此记录")
    db.delete(record)
    db.commit()
    return None