"""学生档案（学生名册）路由。

学生基础信息由本模块维护；参赛情况不在此重复录入，而是按姓名从学生赛事记录
（student_competitions）与其学生成员（student_members）中自动汇总，只读展示。
"""
import csv
import io
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.competition import Competition
from app.models.student import Student
from app.models.student_competition import StudentCompetition, StudentMember
from app.models.user import User
from app.schemas.student import (
    ENROLLMENT_STATUS_IN_SCHOOL,
    StudentCompetitionItem,
    StudentCreate,
    StudentImportFailure,
    StudentImportResult,
    StudentOut,
    StudentUpdate,
    normalize_enrollment_status,
)


router = APIRouter(prefix="/students", tags=["学生档案"])

# 导入模板表头与列别名（顺序即模板列顺序）
IMPORT_TEMPLATE_HEADERS = ["姓名", "性别", "年级", "专业", "特长", "在校状态"]
IMPORT_COLUMN_ALIASES = {
    "name": ("姓名", "学生姓名", "name"),
    "gender": ("性别", "gender"),
    "grade": ("年级", "grade"),
    "major": ("专业", "major"),
    "specialty": ("特长", "专业特长", "specialty"),
    "enrollment_status": ("在校状态", "学籍状态", "状态", "enrollment_status"),
}
IMPORT_FIELD_LABELS = {
    "name": "姓名",
    "gender": "性别",
    "grade": "年级",
    "major": "专业",
    "specialty": "特长",
    "enrollment_status": "在校状态",
}
IMPORT_FIELD_MAX_LENGTH = {
    "name": 50,
    "gender": 10,
    "grade": 30,
    "major": 100,
    "specialty": 200,
    "enrollment_status": 20,
}


def _normalize(text: Optional[str]) -> str:
    return (text or "").strip()


def _aggregate_competitions(
    db: Session, names: List[str], teacher_id: Optional[int]
) -> Dict[str, List[dict]]:
    """按姓名汇总学生赛事记录，同一比赛同一赛道的重复出现合并为一条。

    teacher_id 为 None 时统计全部教师的记录（管理员视角），否则只统计该教师名下记录。
    """
    if not names:
        return {}
    query = (
        db.query(
            func.trim(StudentMember.name),
            StudentCompetition.competition_id,
            Competition.title,
            StudentCompetition.track_name,
            StudentCompetition.preliminary_result,
            StudentCompetition.final_result,
            StudentCompetition.status,
        )
        .join(StudentCompetition, StudentMember.student_competition_id == StudentCompetition.id)
        .join(Competition, Competition.id == StudentCompetition.competition_id)
        .filter(func.trim(StudentMember.name).in_(names))
    )
    if teacher_id is not None:
        query = query.filter(StudentCompetition.teacher_id == teacher_id)

    merged: Dict[tuple, dict] = {}
    # 按更新时间升序遍历，后出现的记录覆盖先出现的字段，等价于保留最新结果
    for name, competition_id, title, track, preliminary, final, status in query.order_by(
        StudentCompetition.updated_at.asc(), StudentCompetition.id.asc()
    ).all():
        key = (name, competition_id, _normalize(track))
        item = merged.get(key)
        if item is None:
            merged[key] = {
                "competition_id": competition_id,
                "competition_title": title or "",
                "track_name": track,
                "preliminary_result": preliminary,
                "final_result": final,
                "status": status,
            }
            continue
        # 同一比赛同一赛道多处出现：用最新记录补齐非空字段
        if track:
            item["track_name"] = track
        if preliminary:
            item["preliminary_result"] = preliminary
        if final:
            item["final_result"] = final
        if status:
            item["status"] = status

    grouped: Dict[str, List[dict]] = {}
    for (name, _, _), item in merged.items():
        grouped.setdefault(name, []).append(item)
    for items in grouped.values():
        items.sort(key=lambda i: (i["competition_title"], _normalize(i["track_name"])))
    return grouped


def _ensure_unique_name(db: Session, teacher_id: int, name: str, exclude_id: Optional[int] = None) -> None:
    query = db.query(Student).filter(Student.teacher_id == teacher_id, Student.name == name)
    if exclude_id is not None:
        query = query.filter(Student.id != exclude_id)
    if query.first():
        raise HTTPException(status_code=400, detail="该教师名下已存在同名学生")


def _teacher_id_for(payload_teacher_id: Optional[int], current_user: User) -> int:
    teacher_id = payload_teacher_id or current_user.id
    if current_user.role != "admin" and teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="只能管理自己的学生")
    return teacher_id


def _cell_text(value) -> str:
    """把单元格值转成去空白文本；整数值的浮点数不带 .0。"""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _parse_import_rows(filename: str, content: bytes) -> Tuple[List[str], List[Tuple[int, List[str]]]]:
    """解析上传文件，返回 (表头, [(行号, 各列文本)])。行号从 2 开始（第 1 行为表头）。"""
    name = (filename or "").lower()
    if name.endswith(".csv"):
        text = None
        for encoding in ("utf-8-sig", "gb18030", "utf-8"):
            try:
                text = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise HTTPException(status_code=400, detail="CSV 文件编码无法识别，请使用 UTF-8 或 GBK 编码")
        rows = [row for row in csv.reader(io.StringIO(text)) if any((c or "").strip() for c in row)]
        if not rows:
            raise HTTPException(status_code=400, detail="文件内容为空")
        header = [_cell_text(c) for c in rows[0]]
        return header, [(idx, [_cell_text(c) for c in row]) for idx, row in enumerate(rows[1:], start=2)]

    if name.endswith((".xlsx", ".xlsm")):
        try:
            workbook = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        except Exception:
            raise HTTPException(status_code=400, detail="Excel 文件解析失败，请确认文件格式正确")
        sheet = workbook.active
        parsed: List[Tuple[int, List[str]]] = []
        header: List[str] = []
        for row_idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = [_cell_text(c) for c in row]
            if row_idx == 1:
                header = cells
                continue
            if not any(cells):
                continue
            parsed.append((row_idx, cells))
        workbook.close()
        if not header:
            raise HTTPException(status_code=400, detail="文件内容为空")
        return header, parsed

    raise HTTPException(status_code=400, detail="仅支持 .xlsx 或 .csv 文件")


def _map_import_columns(header: List[str]) -> Dict[str, int]:
    """按表头别名定位列下标；缺少姓名列直接报错。"""
    col_map: Dict[str, int] = {}
    for idx, cell in enumerate(header):
        text = _normalize(cell)
        if not text:
            continue
        for field, aliases in IMPORT_COLUMN_ALIASES.items():
            if field not in col_map and text in aliases:
                col_map[field] = idx
                break
    if "name" not in col_map:
        raise HTTPException(
            status_code=400,
            detail="导入文件缺少「姓名」列，表头需包含：" + "、".join(IMPORT_TEMPLATE_HEADERS),
        )
    return col_map


def _validate_import_record(values: Dict[str, str]) -> Tuple[Optional[dict], Optional[str]]:
    """校验单行数据，返回 (记录, 错误原因)。"""
    record: Dict[str, Optional[str]] = {}
    for field in ("name", "gender", "grade", "major", "specialty"):
        text = _normalize(values.get(field))
        if len(text) > IMPORT_FIELD_MAX_LENGTH[field]:
            return None, f"{IMPORT_FIELD_LABELS[field]}超过 {IMPORT_FIELD_MAX_LENGTH[field]} 个字符"
        record[field] = text or None

    if not record["name"]:
        return None, "姓名为空（必填）"
    if record["gender"] and record["gender"] not in ("男", "女"):
        return None, "性别只能填「男」或「女」"

    try:
        record["enrollment_status"] = normalize_enrollment_status(values.get("enrollment_status"))
    except ValueError as exc:
        return None, str(exc)
    return record, None


@router.get("", response_model=List[StudentOut])
def list_students(
    keyword: Optional[str] = Query(None, description="按姓名/专业/特长搜索"),
    gender: Optional[str] = Query(None),
    grade: Optional[str] = Query(None),
    enrollment_status: Optional[str] = Query(
        None, description="在校状态：在校 / 已毕业", pattern="^(在校|已毕业)$"
    ),
    teacher_id: Optional[int] = Query(None, description="管理员按归属教师筛选"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Student, User.name).join(User, User.id == Student.teacher_id)
    if current_user.role == "admin":
        if teacher_id:
            query = query.filter(Student.teacher_id == teacher_id)
    else:
        query = query.filter(Student.teacher_id == current_user.id)
    if keyword:
        query = query.filter(
            or_(
                Student.name.contains(keyword),
                Student.major.contains(keyword),
                Student.specialty.contains(keyword),
            )
        )
    if gender:
        query = query.filter(Student.gender == gender)
    if grade:
        query = query.filter(Student.grade == grade)
    if enrollment_status:
        query = query.filter(Student.enrollment_status == enrollment_status)

    rows = query.order_by(Student.created_at.desc(), Student.id.desc()).all()
    names = sorted({_normalize(s.name) for s, _ in rows if _normalize(s.name)})
    agg = _aggregate_competitions(
        db, names, None if current_user.role == "admin" else current_user.id
    )

    result: List[StudentOut] = []
    for student, teacher_name in rows:
        item = StudentOut.model_validate(student)
        item.teacher_name = teacher_name
        item.competitions = [
            StudentCompetitionItem(**c) for c in agg.get(_normalize(student.name), [])
        ]
        result.append(item)
    return result


@router.post("", response_model=StudentOut, status_code=201)
def create_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    teacher_id = _teacher_id_for(payload.teacher_id, current_user)
    teacher = db.query(User).filter(User.id == teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="归属教师不存在")
    name = _normalize(payload.name)
    if not name:
        raise HTTPException(status_code=400, detail="学生姓名不能为空")
    _ensure_unique_name(db, teacher_id, name)

    student = Student(
        teacher_id=teacher_id,
        name=name,
        gender=_normalize(payload.gender) or None,
        grade=_normalize(payload.grade) or None,
        major=_normalize(payload.major) or None,
        specialty=_normalize(payload.specialty) or None,
        enrollment_status=_normalize(payload.enrollment_status) or ENROLLMENT_STATUS_IN_SCHOOL,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return _student_out(db, student, teacher.name, current_user)


@router.get("/import-template")
def download_import_template(current_user: User = Depends(get_current_user)):
    """下载学生导入模板（xlsx）。"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "学生导入模板"
    sheet.append(IMPORT_TEMPLATE_HEADERS)
    sheet.append(["张三", "男", "2023级", "计算机科学与技术", "算法设计", ENROLLMENT_STATUS_IN_SCHOOL])
    sheet.append(["李四", "女", "2022级", "软件工程", "前端开发", "已毕业"])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for idx, width in enumerate((14, 8, 16, 28, 28, 12), start=1):
        sheet.column_dimensions[get_column_letter(idx)].width = width
    sheet.freeze_panes = "A2"

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="student_import_template.xlsx"'},
    )


@router.post("/import", response_model=StudentImportResult)
def import_students(
    file: UploadFile = File(...),
    teacher_id: Optional[int] = Form(None, description="管理员可指定归属教师"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """批量导入学生（xlsx / csv）。逐行校验，允许部分成功，失败行返回行号与原因。"""
    target_teacher_id = _teacher_id_for(teacher_id, current_user)
    teacher = db.query(User).filter(User.id == target_teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="归属教师不存在")

    content = file.file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    header, rows = _parse_import_rows(file.filename or "", content)
    col_map = _map_import_columns(header)

    existing_names = {
        _normalize(name)
        for (name,) in db.query(Student.name).filter(Student.teacher_id == target_teacher_id).all()
    }
    seen_rows: Dict[str, int] = {}
    failures: List[StudentImportFailure] = []
    pending: List[Student] = []
    total = 0

    for row_idx, cells in rows:
        values = {
            field: cells[col] if col < len(cells) else ""
            for field, col in col_map.items()
        }
        if not any(_normalize(v) for v in values.values()):
            continue  # 整行空值跳过，不计入导入总数
        total += 1
        display_name = _normalize(values.get("name")) or None
        record, error = _validate_import_record(values)
        if error:
            failures.append(StudentImportFailure(row=row_idx, name=display_name, reason=error))
            continue
        name = record["name"]
        if name in existing_names:
            failures.append(
                StudentImportFailure(row=row_idx, name=name, reason="该教师名下已存在同名学生")
            )
            continue
        if name in seen_rows:
            failures.append(
                StudentImportFailure(
                    row=row_idx, name=name, reason=f"与第 {seen_rows[name]} 行姓名重复"
                )
            )
            continue
        seen_rows[name] = row_idx
        pending.append(Student(teacher_id=target_teacher_id, **record))

    if pending:
        db.add_all(pending)
        db.commit()
        for student in pending:
            db.refresh(student)

    names = [_normalize(s.name) for s in pending]
    agg = _aggregate_competitions(db, names, None if current_user.role == "admin" else current_user.id)
    created: List[StudentOut] = []
    for student in pending:
        item = StudentOut.model_validate(student)
        item.teacher_name = teacher.name
        item.competitions = [
            StudentCompetitionItem(**c) for c in agg.get(_normalize(student.name), [])
        ]
        created.append(item)

    return StudentImportResult(
        total=total,
        success_count=len(created),
        failure_count=len(failures),
        created=created,
        failures=failures,
    )


@router.get("/{student_id}", response_model=StudentOut)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student, teacher_name = _get_visible_student(db, student_id, current_user)
    return _student_out(db, student, teacher_name, current_user)


@router.put("/{student_id}", response_model=StudentOut)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student, teacher_name = _get_visible_student(db, student_id, current_user)

    data = payload.model_dump(exclude_unset=True)
    if "teacher_id" in data:
        new_teacher_id = _teacher_id_for(data.pop("teacher_id"), current_user)
        if new_teacher_id != student.teacher_id:
            teacher = db.query(User).filter(User.id == new_teacher_id).first()
            if not teacher:
                raise HTTPException(status_code=404, detail="归属教师不存在")
            student.teacher_id = new_teacher_id
            teacher_name = teacher.name
    if "name" in data:
        name = _normalize(data.pop("name"))
        if not name:
            raise HTTPException(status_code=400, detail="学生姓名不能为空")
        if name != student.name:
            _ensure_unique_name(db, student.teacher_id, name, exclude_id=student.id)
            student.name = name
    for field in ("gender", "grade", "major", "specialty"):
        if field in data:
            setattr(student, field, _normalize(data.pop(field)) or None)
    if "enrollment_status" in data:
        student.enrollment_status = (
            _normalize(data.pop("enrollment_status")) or ENROLLMENT_STATUS_IN_SCHOOL
        )

    db.commit()
    db.refresh(student)
    return _student_out(db, student, teacher_name, current_user)


@router.delete("/{student_id}", status_code=204)
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student, _ = _get_visible_student(db, student_id, current_user)
    db.delete(student)
    db.commit()
    return None


def _get_visible_student(db: Session, student_id: int, current_user: User):
    row = (
        db.query(Student, User.name)
        .join(User, User.id == Student.teacher_id)
        .filter(Student.id == student_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="学生不存在")
    student, teacher_name = row
    if current_user.role != "admin" and student.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="只能管理自己的学生")
    return student, teacher_name


def _student_out(db: Session, student: Student, teacher_name: Optional[str], current_user: User) -> StudentOut:
    item = StudentOut.model_validate(student)
    item.teacher_name = teacher_name
    name = _normalize(student.name)
    agg = _aggregate_competitions(
        db, [name], None if current_user.role == "admin" else current_user.id
    )
    item.competitions = [StudentCompetitionItem(**c) for c in agg.get(name, [])]
    return item
