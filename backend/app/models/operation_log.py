"""OperationLog model - audit trail of write operations."""
from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.db.base import Base


class OperationLog(Base):
    __tablename__ = "operation_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, comment="操作人 ID（未登录时为空）")
    operator = Column(String(100), nullable=True, index=True, comment="操作人用户名")
    operator_name = Column(String(100), nullable=True, comment="操作人姓名")
    method = Column(String(10), nullable=False, comment="HTTP 方法")
    path = Column(String(300), nullable=False, comment="接口路径")
    module = Column(String(60), nullable=True, index=True, comment="业务模块")
    action = Column(String(300), nullable=True, comment="简要对象信息（已脱敏）")
    status_code = Column(Integer, nullable=False, comment="HTTP 状态码")
    result = Column(String(20), nullable=False, index=True, comment="success / failed")
    ip = Column(String(64), nullable=True, index=True, comment="来源 IP")
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
