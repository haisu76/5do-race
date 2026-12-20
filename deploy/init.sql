# 部署时由 docker-compose 自动创建数据库
# 此文件仅作为初始化 SQL 参考，可通过 docker exec 进入 postgres 容器手动执行

-- 创建扩展（如需）
-- CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 数据库完全由 SQLAlchemy 创建，无需预先建表
-- 首次启动后端容器时会自动建表
