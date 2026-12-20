"""智能导入 API：文件/网址 -> DeepSeek 结构化 -> 预览 -> 确认落库。"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin, get_current_user
from app.db.session import get_db
from app.models.project import Project
from app.models.reference_project import ReferenceProject
from app.models.user import User
from app.schemas.ai_import import (
    AiImportConfigOut,
    AiImportConfigUpdate,
    AiImportStatusOut,
    ConfirmOut,
    ConfirmRequest,
    ParseMeta,
    PreviewOut,
)
from app.schemas.project import ProjectCreate
from app.schemas.reference_project import ReferenceProjectCreate
from app.services import deepseek_service
from app.services.document_extract import MAX_UPLOAD_BYTES, extract_from_upload, extract_from_url


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai-import", tags=["智能导入"])

FIELD_LABELS = {
    "title": "项目名称",
    "summary": "简介",
    "description": "描述",
    "category": "分类",
    "tags": "标签",
    "status": "状态",
    "source": "来源",
    "source_date": "时间",
}


def _normalize_target(target: Optional[str]) -> str:
    value = (target or "reference").strip().lower()
    if value not in deepseek_service.TARGETS:
        raise HTTPException(status_code=400, detail="目标库参数不正确，仅支持 project / reference")
    return value


@router.get("/status", response_model=AiImportStatusOut)
def get_status(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """智能导入可用状态：未配置时给出明确提示，而不是抛错。"""
    return AiImportStatusOut(**deepseek_service.status(db))


@router.get("/config", response_model=AiImportConfigOut)
def get_config(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """管理员读取 DeepSeek 配置（密钥脱敏）。"""
    return AiImportConfigOut(**deepseek_service.public_config(db))


@router.put("/config", response_model=AiImportConfigOut)
def update_config(
    payload: AiImportConfigUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """管理员保存 DeepSeek 配置；密钥留空表示保持不变。"""
    try:
        data = deepseek_service.save_config(
            db,
            enabled=payload.enabled,
            base_url=payload.base_url,
            model=payload.model,
            api_key=payload.api_key,
            clear_api_key=payload.clear_api_key,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("保存 DeepSeek 配置失败")
        raise HTTPException(status_code=500, detail="保存 DeepSeek 配置失败，请稍后重试")
    return AiImportConfigOut(**data)


@router.post("/preview", response_model=PreviewOut)
def preview_import(
    target: str = Form("reference"),
    url: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """解析文件或网页，返回可编辑的结构化预览（不写库）。"""
    target = _normalize_target(target)

    if file is not None and file.filename:
        content = file.file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=400,
                detail=f"文件超过 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB 上限，请压缩或拆分后上传",
            )
        extracted = extract_from_upload(file.filename, content)
    elif url and url.strip():
        extracted = extract_from_url(url.strip())
    else:
        raise HTTPException(status_code=400, detail="请先上传文件或填写网址")

    try:
        result = deepseek_service.extract_preview(db, extracted.text, target, extracted)
    except deepseek_service.DeepSeekNotConfigured as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except deepseek_service.DeepSeekError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except HTTPException:
        raise
    except Exception:
        logger.exception("智能导入解析失败")
        raise HTTPException(status_code=500, detail="智能导入解析失败，请重试")

    return PreviewOut(
        target=target,
        source_type=extracted.source_type,
        source_name=extracted.source_name,
        source_url=extracted.source_url,
        text_length=result["text_length"],
        text_preview=result["text_preview"],
        fields=result["fields"],
        meta=ParseMeta(**result["meta"]),
        warnings=result["warnings"],
    )


def _clean_tags(tags) -> list:
    if not isinstance(tags, list):
        return []
    result = []
    for item in tags:
        text = str(item).strip()[:40]
        if text and text not in result:
            result.append(text)
    return result[:20]


@router.post("/confirm", response_model=ConfirmOut, status_code=201)
def confirm_import(
    payload: ConfirmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """用户确认预览后写入对应库；字段校验失败不会留下脏数据。"""
    target = _normalize_target(payload.target)
    fields = dict(payload.fields or {})
    title = str(fields.get("title") or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="请先填写项目名称再写入")
    fields["title"] = title

    try:
        if target == "reference":
            data = ReferenceProjectCreate.model_validate(fields)
            record = ReferenceProject(
                title=data.title,
                description=data.description,
                source=data.source,
                source_date=data.source_date,
                category=data.category,
                tags=_clean_tags(data.tags),
                created_by=current_user.id,
            )
        else:
            data = ProjectCreate.model_validate(fields)
            record = Project(
                title=data.title,
                summary=data.summary,
                description=data.description,
                category=data.category,
                tags=_clean_tags(data.tags),
                status=data.status,
                source=data.source,
                created_by=current_user.id,
            )
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        loc = str((first.get("loc") or ["字段"])[0])
        label = FIELD_LABELS.get(loc, loc)
        raise HTTPException(status_code=400, detail=f"{label}不符合要求，请检查后重试")

    db.add(record)
    db.commit()
    db.refresh(record)
    return ConfirmOut(target=target, id=record.id, title=record.title)
