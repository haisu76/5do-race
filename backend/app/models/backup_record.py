"""BackupRecord model - history of database backups."""
from sqlalchemy import BigInteger, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.db.base import Base


class BackupRecord(Base):
    __tablename__ = "backup_records"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(200), nullable=True, comment="备份文件名")
    file_path = Column(String(500), nullable=True, comment="备份文件绝对路径")
    size_bytes = Column(BigInteger, nullable=False, default=0, comment="备份文件大小（字节）")
    status = Column(String(20), nullable=False, default="running", index=True, comment="success / failed")
    trigger = Column(String(20), nullable=False, default="manual", comment="manual / scheduled")
    db_type = Column(String(20), nullable=True, comment="postgresql / sqlite")
    operator = Column(String(100), nullable=True, comment="触发备份的用户名")
    message = Column(Text, nullable=True, comment="失败原因或补充说明")
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
