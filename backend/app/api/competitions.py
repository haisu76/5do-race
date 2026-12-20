"""Competition CRUD routes."""
import io
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import or_, cast, String
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.competition import Competition
from app.schemas.competition import (
    COMPETITION_LEVELS,
    COMPETITION_STATUSES,
    COMPETITION_TYPES,
    CompetitionAwardSetupUpdate,
    CompetitionCreate,
    CompetitionImportFailure,
    CompetitionImportResult,
    CompetitionOut,
    CompetitionUpdate,
)
from app.services.import_utils import (
    is_blank_row,
    map_columns,
    parse_date_text,
    parse_import_rows,
    parse_int_text,
    row_values,
    split_multi_values,
)


router = APIRouter(prefix="/competitions", tags=["比赛管理"])

# 批量导入模板表头与列别名（顺序即模板列顺序）
IMPORT_TEMPLATE_HEADERS = [
    "比赛名称",
    "主办方",
    "级别",
    "类型",
    "状态",
    "初赛时间",
    "决赛时间",
    "报名截止",
    "推荐指数",
]
IMPORT_COLUMN_ALIASES = {
    "title": ("比赛名称", "比赛名", "赛事名称", "名称", "title"),
    "organizer": ("主办方", "主办单位", "organizer"),
    "level": ("级别", "等级", "比赛级别", "level"),
    "type": ("类型", "比赛类型", "type"),
    "status": ("状态", "比赛状态", "赛事状态", "status"),
    "preliminary_date": ("初赛时间", "初赛日期", "预赛时间", "preliminary_date"),
    "final_date": ("决赛时间", "决赛日期", "final_date"),
    "registration_deadline": ("报名截止", "报名截止时间", "报名截止日期", "registration_deadline"),
    "weight": ("推荐指数", "权重", "推荐度", "weight"),
}
IMPORT_FIELD_LABELS = {
    "title": "比赛名称",
    "organizer": "主办方",
    "level": "级别",
    "type": "类型",
    "status": "状态",
    "preliminary_date": "初赛时间",
    "final_date": "决赛时间",
    "registration_deadline": "报名截止",
    "weight": "推荐指数",
}
IMPORT_REQUIRED_FIELDS = ("title",)
IMPORT_MAX_LENGTH = {"title": 200, "organizer": 200}


def _text(value: Optional[str]) -> str:
    return (value or "").strip()


def _validate_import_row(values: Dict[str, str]) -> Tuple[Optional[dict], Optional[str]]:
    """校验单行数据，返回 (比赛字段, 错误原因)。"""
    title = _text(values.get("title"))
    if not title:
        return None, "比赛名称为空（必填）"
    if len(title) > IMPORT_MAX_LENGTH["title"]:
        return None, f"比赛名称超过 {IMPORT_MAX_LENGTH['title']} 个字符"

    organizer = _text(values.get("organizer"))
    if len(organizer) > IMPORT_MAX_LENGTH["organizer"]:
        return None, f"主办方超过 {IMPORT_MAX_LENGTH['organizer']} 个字符"

    level = _text(values.get("level"))
    if level and level not in COMPETITION_LEVELS:
        return None, "级别只能填：" + "、".join(COMPETITION_LEVELS)

    status = _text(values.get("status"))
    if status and status not in COMPETITION_STATUSES:
        return None, "状态只能填：" + "、".join(COMPETITION_STATUSES)

    types = split_multi_values(values.get("type"))
    for item in types:
        if item not in COMPETITION_TYPES:
            return None, f"类型「{item}」不在可选范围：" + "、".join(COMPETITION_TYPES)

    try:
        preliminary_date = parse_date_text(values.get("preliminary_date"), "初赛时间")
        final_date = parse_date_text(values.get("final_date"), "决赛时间")
        registration_deadline = parse_date_text(values.get("registration_deadline"), "报名截止")
        weight = parse_int_text(values.get("weight"), "推荐指数")
    except ValueError as exc:
        return None, str(exc)
    if weight is not None and not 1 <= weight <= 5:
        return None, "推荐指数需为 1-5 的整数"

    return {
        "title": title,
        "organizer": organizer or None,
        "level": level or None,
        "type": types or None,
        "status": status or "待报名",
        "preliminary_date": preliminary_date,
        "final_date": final_date,
        "registration_deadline": registration_deadline,
        "weight": 3 if weight is None else weight,
    }, None


@router.get("", response_model=List[CompetitionOut])
def list_competitions(
    keyword: Optional[str] = Query(None),
    type: Optional[List[str]] = Query(None),
    level: Optional[str] = Query(None),
    status: Optional[str] = Query(None, description="按状态过滤"),
    audience: Optional[str] = Query(None, description="按归属过滤：teacher/student"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Competition)
    if audience in ("teacher", "student"):
        # 比赛库按归属区分：教师侧看 teacher/both，学生侧看 student/both
        query = query.filter(or_(Competition.audience == audience, Competition.audience == "both"))
    if keyword:
        query = query.filter(
            or_(
                Competition.title.contains(keyword),
                Competition.organizer.contains(keyword),
                Competition.location.contains(keyword),
                Competition.participants.contains(keyword),
                Competition.work_name.contains(keyword),
            )
        )
    if type:
        # type 为 JSON 数组列：PostgreSQL 的 json 不支持 LIKE/相等比较，先转文本再匹配
        type_text = cast(Competition.type, String)
        query = query.filter(or_(*[type_text.contains(t, autoescape=True) for t in type]))
    if level:
        query = query.filter(Competition.level == level)
    if status:
        query = query.filter(Competition.status == status)
    # 排序：按权重降序，再按初赛时间倒序
    return query.order_by(
        Competition.weight.desc(),
        Competition.preliminary_date.desc().nullslast(),
        Competition.id.desc(),
    ).all()


@router.post("", response_model=CompetitionOut, status_code=201)
def create_competition(
    payload: CompetitionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    comp = Competition(**payload.model_dump(), source="手工录入", created_by=current_user.id)
    db.add(comp)
    db.commit()
    db.refresh(comp)
    return comp


@router.get("/import-template")
def download_import_template(_: User = Depends(get_current_user)):
    """下载教师赛事批量导入模板（xlsx）。"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "教师赛事导入模板"
    sheet.append(IMPORT_TEMPLATE_HEADERS)
    sheet.append(["中国国际大学生创新大赛", "教育部", "国家级", "作品赛、项目", "待报名", "2026-03-01", "2026-06-15", "2026-02-10", 5])
    sheet.append(["全国大学生信息安全竞赛", "教育部高教司", "国家级", "CTF", "已报名", "2026-04-10", "2026-05-20", "2026-03-20", 4])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for idx, width in enumerate((32, 22, 10, 18, 10, 14, 14, 14, 10), start=1):
        sheet.column_dimensions[get_column_letter(idx)].width = width
    sheet.freeze_panes = "A2"

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="teacher_competition_import_template.xlsx"'},
    )


@router.post("/import", response_model=CompetitionImportResult)
def import_competitions(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """批量导入教师赛事（xlsx / csv）。逐行校验，允许部分成功，失败行返回行号与原因。"""
    content = file.file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    header, rows = parse_import_rows(file.filename or "", content)
    col_map = map_columns(header, IMPORT_COLUMN_ALIASES, IMPORT_REQUIRED_FIELDS, IMPORT_FIELD_LABELS, IMPORT_TEMPLATE_HEADERS)

    existing_titles = {
        _text(title)
        for (title,) in db.query(Competition.title)
        .filter(Competition.audience.in_(("teacher", "both")))
        .all()
    }
    seen_rows: Dict[str, int] = {}
    failures: List[CompetitionImportFailure] = []
    pending: List[Competition] = []
    total = 0

    for row_idx, cells in rows:
        values = row_values(cells, col_map)
        if is_blank_row(values):
            continue  # 整行空值跳过，不计入导入总数
        total += 1
        display_title = _text(values.get("title")) or None
        record, error = _validate_import_row(values)
        if error:
            failures.append(CompetitionImportFailure(row=row_idx, title=display_title, reason=error))
            continue
        title = record["title"]
        if title in existing_titles:
            failures.append(
                CompetitionImportFailure(row=row_idx, title=title, reason="比赛库中已存在同名比赛，请直接编辑原记录")
            )
            continue
        if title in seen_rows:
            failures.append(
                CompetitionImportFailure(
                    row=row_idx, title=title, reason=f"与第 {seen_rows[title]} 行比赛名称重复"
                )
            )
            continue
        seen_rows[title] = row_idx
        pending.append(Competition(**record, audience="teacher", created_by=current_user.id))

    if pending:
        db.add_all(pending)
        db.commit()
        for comp in pending:
            db.refresh(comp)

    return CompetitionImportResult(
        total=total,
        success_count=len(pending),
        failure_count=len(failures),
        created=[CompetitionOut.model_validate(comp) for comp in pending],
        failures=failures,
    )


@router.get("/{comp_id}", response_model=CompetitionOut)
def get_competition(
    comp_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    comp = db.query(Competition).filter(Competition.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="比赛不存在")
    return comp


@router.put("/{comp_id}/award-setup", response_model=CompetitionOut)
def update_competition_award_setup(
    comp_id: int,
    payload: CompetitionAwardSetupUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """奖项设置属于这场比赛本身的共享信息，教师赛事/学生赛事都可修改，会同步影响该比赛下所有记录。"""
    comp = db.query(Competition).filter(Competition.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="比赛不存在")
    award_setup = (payload.award_setup or "").strip()
    comp.award_setup = award_setup or None
    db.commit()
    db.refresh(comp)
    return comp


@router.put("/{comp_id}", response_model=CompetitionOut)
def update_competition(
    comp_id: int,
    payload: CompetitionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    comp = db.query(Competition).filter(Competition.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="比赛不存在")
    if comp.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权修改此比赛")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(comp, k, v)
    db.commit()
    db.refresh(comp)
    return comp


@router.delete("/{comp_id}", status_code=204)
def delete_competition(
    comp_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    comp = db.query(Competition).filter(Competition.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="比赛不存在")
    if comp.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权删除此比赛")
    db.delete(comp)
    db.commit()
    return None
