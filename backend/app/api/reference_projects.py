"""ReferenceProject (inspiration library) routes."""
import io
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.project import Project
from app.models.reference_project import ReferenceProject
from app.schemas.reference_project import (
    AttentionRequest,
    PromoteRequest,
    ReferenceProjectCreate,
    ReferenceProjectImport,
    ReferenceProjectOut,
    ReferenceProjectUpdate,
)
from app.schemas.project import ProjectOut


router = APIRouter(prefix="/reference-projects", tags=["参考项目"])


def _apply_attention(record: ReferenceProject, level: int) -> None:
    """写入关注指数，并同步旧字段 is_favorite / favorited_at。"""
    level = max(0, min(3, int(level)))
    if level > 0 and record.attention_level == 0:
        # 首次关注记录时间；星级调整时保留原关注时间
        record.favorited_at = datetime.now(timezone.utc)
    if level == 0:
        record.favorited_at = None
    record.attention_level = level
    record.is_favorite = level > 0


@router.get("", response_model=List[ReferenceProjectOut])
def list_reference_projects(
    keyword: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    is_used: Optional[bool] = Query(None),
    attention_level: Optional[int] = Query(None, ge=0, le=3, description="按关注指数精确筛选（0 未关注，1-3 星）"),
    attention_min: Optional[int] = Query(None, ge=1, le=3, description="按关注指数下限筛选，如 1 表示已关注"),
    is_favorite: Optional[bool] = Query(None, description="兼容旧参数：true 等同已关注"),
    sort: Optional[str] = Query(None, description="排序：attention（关注指数优先，默认）| created（最新优先）"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(ReferenceProject)
    if keyword:
        query = query.filter(
            (ReferenceProject.title.contains(keyword)) | (ReferenceProject.description.contains(keyword))
        )
    if category:
        query = query.filter(ReferenceProject.category == category)
    if is_used is not None:
        query = query.filter(ReferenceProject.is_used == is_used)
    if attention_level is not None:
        query = query.filter(ReferenceProject.attention_level == attention_level)
    if attention_min is not None:
        query = query.filter(ReferenceProject.attention_level >= attention_min)
    if is_favorite is not None:
        # 旧参数语义：已收藏 = 关注指数大于 0
        query = query.filter(
            ReferenceProject.attention_level > 0
            if is_favorite
            else ReferenceProject.attention_level == 0
        )
    if sort == "created":
        return query.order_by(ReferenceProject.created_at.desc()).all()
    # 默认关注指数优先，同星级按创建时间倒序
    return query.order_by(
        ReferenceProject.attention_level.desc(),
        ReferenceProject.created_at.desc(),
    ).all()


@router.post("", response_model=ReferenceProjectOut, status_code=201)
def create_reference_project(
    payload: ReferenceProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = ReferenceProject(
        title=payload.title,
        description=payload.description,
        source=payload.source,
        category=payload.category,
        tags=payload.tags,
        created_by=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.post("/import", response_model=List[ReferenceProjectOut], status_code=201)
def import_reference_projects(
    payload: ReferenceProjectImport,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Bulk import reference projects (e.g. from CSV)."""
    created = []
    for item in payload.items:
        record = ReferenceProject(
            title=item.title,
            description=item.description,
            source=item.source,
            source_date=item.source_date,
            category=item.category,
            tags=item.tags,
            created_by=current_user.id,
        )
        db.add(record)
        db.flush()
        created.append(record)
    db.commit()
    for r in created:
        db.refresh(r)
    return created


@router.post("/import-excel", response_model=List[ReferenceProjectOut], status_code=201)
def import_reference_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Import reference projects from Excel (.xlsx) file.
    Expected columns: 序号, 项目名, 项目来源, 时间
    """
    import openpyxl

    if not file.filename or not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="仅支持 .xlsx 或 .xls 文件")

    content = file.file.read()
    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active

    # 读取表头，确定列映射
    header_row = [str(cell.value or "").strip() for cell in ws[1]]
    col_map = {}
    for h in header_row:
        if h in ("序号", "序号"):
            col_map["seq"] = header_row.index(h)
        elif h in ("项目名", "项目名称", "标题", "title"):
            col_map["title"] = header_row.index(h)
        elif h in ("项目来源", "来源", "source"):
            col_map["source"] = header_row.index(h)
        elif h in ("时间", "日期", "年份", "source_date"):
            col_map["source_date"] = header_row.index(h)

    if "title" not in col_map:
        raise HTTPException(status_code=400, detail="Excel 缺少「项目名」列")

    created = []
    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        title = str(row[col_map["title"]]).strip() if row[col_map["title"]] is not None else ""
        if not title:
            continue

        source = str(row[col_map["source"]]).strip() if col_map.get("source") is not None and row[col_map["source"]] is not None else None
        source_date_raw = row[col_map["source_date"]] if col_map.get("source_date") is not None and row[col_map["source_date"]] is not None else None
        source_date = str(source_date_raw).strip() if source_date_raw else None

        record = ReferenceProject(
            title=title,
            source=source,
            source_date=source_date,
            created_by=current_user.id,
        )
        db.add(record)
        db.flush()
        created.append(record)

    db.commit()
    for r in created:
        db.refresh(r)
    return created


@router.put("/{ref_id}", response_model=ReferenceProjectOut)
def update_reference_project(
    ref_id: int,
    payload: ReferenceProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(ReferenceProject).filter(ReferenceProject.id == ref_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权修改此记录")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(record, k, v)
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{ref_id}", status_code=204)
def delete_reference_project(
    ref_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(ReferenceProject).filter(ReferenceProject.id == ref_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权删除此记录")
    db.delete(record)
    db.commit()
    return None


def _set_attention(
    ref_id: int, payload: Optional[AttentionRequest], db: Session
) -> ReferenceProject:
    """设置关注指数；payload 为空时在 0 与 1 星之间切换（兼容旧交互）。"""
    record = db.query(ReferenceProject).filter(ReferenceProject.id == ref_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    if payload is not None and payload.attention_level is not None:
        level = payload.attention_level
    elif payload is not None and payload.is_favorite is not None:
        # 旧前端只传布尔值：true 至少 1 星（保留更高星级），false 清零
        level = max(record.attention_level, 1) if payload.is_favorite else 0
    else:
        level = 0 if record.attention_level > 0 else 1

    _apply_attention(record, level)
    db.commit()
    db.refresh(record)
    return record


@router.post("/{ref_id}/attention", response_model=ReferenceProjectOut)
def set_reference_attention(
    ref_id: int,
    payload: Optional[AttentionRequest] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """关注指数：0 星取消关注，1-3 星设置星级。"""
    return _set_attention(ref_id, payload, db)


@router.post("/{ref_id}/favorite", response_model=ReferenceProjectOut)
def toggle_reference_favorite(
    ref_id: int,
    payload: Optional[AttentionRequest] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """兼容旧接口：收藏 / 取消收藏，等价于设置 1 星 / 0 星关注。"""
    return _set_attention(ref_id, payload, db)


@router.post("/{ref_id}/promote", response_model=ProjectOut)
def promote_to_project(
    ref_id: int,
    payload: PromoteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Promote a reference project to a real project in the past-project library."""
    ref = db.query(ReferenceProject).filter(ReferenceProject.id == ref_id).first()
    if not ref:
        raise HTTPException(status_code=404, detail="参考项目不存在")
    if ref.is_used:
        raise HTTPException(status_code=400, detail="此参考项目已被提升过")

    project = Project(
        title=payload.title or ref.title,
        summary=payload.summary or ref.description,
        description=payload.description or ref.description,
        category=payload.category or ref.category,
        tags=payload.tags or ref.tags,
        status="迭代中",
        source="参考项目提升",
        source_reference_id=ref.id,
        created_by=current_user.id,
    )
    db.add(project)
    db.flush()
    ref.is_used = True
    ref.promoted_project_id = project.id
    db.commit()
    db.refresh(project)
    return project
