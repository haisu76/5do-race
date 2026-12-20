"""操作日志查询 API（仅管理员）。"""
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin
from app.core.middleware import MODULE_LABELS
from app.db.session import get_db
from app.models.operation_log import OperationLog
from app.models.user import User
from app.schemas.operation_log import (
    OperationLogListOut,
    OperationLogModuleOut,
    OperationLogOut,
)

router = APIRouter(prefix="/operation-logs", tags=["操作日志"])


def _parse_datetime(value: Optional[str]) -> Optional[datetime]:
    text = (value or "").strip()
    if not text:
        return None
    normalized = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    # 统一转换为 naive UTC，与数据库中的时间存储保持一致
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


@router.get("/modules", response_model=List[OperationLogModuleOut])
def list_modules(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    """筛选项：模块列表（结合日志中实际出现过的模块）。"""
    used = {row[0] for row in db.query(OperationLog.module).distinct().all() if row[0]}
    values = set(MODULE_LABELS.keys()) | used
    result = [OperationLogModuleOut(value=key, label=MODULE_LABELS.get(key, key)) for key in sorted(values)]
    return result


@router.get("/operators", response_model=List[str])
def list_operators(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    rows = db.query(OperationLog.operator).filter(OperationLog.operator.isnot(None)).distinct().all()
    return sorted({row[0] for row in rows if row[0]})


@router.get("", response_model=OperationLogListOut)
def list_logs(
    start: Optional[str] = Query(default=None, description="开始时间（ISO）"),
    end: Optional[str] = Query(default=None, description="结束时间（ISO）"),
    operator: Optional[str] = Query(default=None, description="操作人（模糊匹配）"),
    module: Optional[str] = Query(default=None, description="业务模块"),
    result: Optional[str] = Query(default=None, description="success / failed"),
    keyword: Optional[str] = Query(default=None, description="路径或对象信息关键字"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """按时间范围 / 操作人 / 模块 / 结果筛选操作日志，按时间倒序分页。"""
    query = db.query(OperationLog)

    start_dt = _parse_datetime(start)
    if start_dt:
        query = query.filter(OperationLog.created_at >= start_dt)
    end_dt = _parse_datetime(end)
    if end_dt:
        # 只给日期时按自然日包含结束当天
        if len((end or "").strip()) <= 10:
            end_dt = end_dt + timedelta(days=1)
        query = query.filter(OperationLog.created_at < end_dt)

    if operator:
        like = f"%{operator.strip()}%"
        query = query.filter(
            or_(OperationLog.operator.ilike(like), OperationLog.operator_name.ilike(like))
        )
    if module:
        query = query.filter(OperationLog.module == module)
    if result:
        query = query.filter(OperationLog.result == result)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(OperationLog.path.ilike(like), OperationLog.action.ilike(like))
        )

    total = query.with_entities(func.count(OperationLog.id)).scalar() or 0
    rows = (
        query.order_by(OperationLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        OperationLogOut(
            id=row.id,
            user_id=row.user_id,
            operator=row.operator,
            operator_name=row.operator_name,
            method=row.method,
            path=row.path,
            module=row.module,
            action=row.action,
            status_code=row.status_code,
            result=row.result,
            ip=row.ip,
            created_at=row.created_at.isoformat() if row.created_at else None,
        )
        for row in rows
    ]
    return OperationLogListOut(items=items, total=total, page=page, page_size=page_size)
