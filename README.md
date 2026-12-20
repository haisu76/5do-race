# 高校竞赛项目管理平台

为高校教师团队打造的竞赛管理与项目沉淀平台。

## 核心功能

1. **比赛管理**：录入/查询比赛基础信息（主办方、时间、地点、级别、规模、类型）
2. **教师自己参赛**：记录教师参加的比赛（角色、队伍、获奖）
3. **指导学生参赛**：记录教师指导学生参加的比赛（队伍、学生名单、获奖）
4. **建设项目**：沉淀可迭代复用的项目方案，记录每次"迭代到哪个比赛"
5. **参考项目**：收集灵感项目名，支持批量导入和"提升为建设项目"
6. **多用户协作**：支持多教师账号，管理员可管理用户
7. **统计仪表盘**：参赛总数、获奖分布、按级别/类型可视化

## 技术栈

- 后端：FastAPI + SQLAlchemy + PostgreSQL + JWT
- 前端：Vue 3 + Vite + Element Plus + Pinia + ECharts
- 部署：Docker Compose

## 目录结构

```
.
├── backend/                # FastAPI 后端
├── frontend/               # Vue 3 前端
├── deploy/                 # Docker Compose 部署
├── design/                 # Logo 等设计资源
└── docs/                   # 文档
```

## 快速开始（Docker 推荐）

### 1. 准备环境

- 安装 [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- 确保 80、5432 端口未被占用

### 2. 配置后端环境变量

```bash
cd backend
cp .env.example .env
# 编辑 .env，务必修改 SECRET_KEY 为强随机字符串，并修改初始管理员密码
```

### 3. 启动

```bash
cd deploy
docker-compose up -d
```

### 4. 访问

打开浏览器访问 `http://localhost`，使用默认管理员账户登录：

```
用户名：admin
密  码：admin123  （首次登录后请立即修改）
```

### 5. 创建第一个教师账户

以管理员登录后，进入「用户管理」→ 新增用户，角色选「教师」。

---

## 本地开发

### 后端

```bash
cd backend
python -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # macOS/Linux
pip install -r requirements.txt

# 需要本地有 PostgreSQL，或修改 .env 的 DATABASE_URL
# 启动服务（首次启动会自动建表 + 创建 admin 账户）
uvicorn app.main:app --reload
```

API 文档：`http://localhost:8000/docs`

### 前端

```bash
cd frontend
npm install
npm run dev
```

开发环境默认代理 `/api` 到 `http://localhost:8000`。

---

## 生产部署

### 云服务器一键部署

1. 购买云服务器（推荐 2 核 4G，CentOS / Ubuntu 均可）
2. 安装 Docker 与 Docker Compose
3. 克隆代码到服务器
4. 修改 `backend/.env`（修改 `SECRET_KEY`、管理员密码、`CORS_ORIGINS`）
5. 执行 `cd deploy && docker-compose up -d`
6. 在云控制台安全组放行 80 端口（建议同时配置 HTTPS）
7. 访问服务器公网 IP 即可

### 数据备份

PostgreSQL 数据存储在 `postgres_data` 命名卷中，建议：

- 定期使用 `docker exec competition-postgres pg_dump -U competition competition_db > backup.sql` 备份
- 云服务器上启用云盘快照

### 升级

```bash
cd deploy
docker-compose pull
docker-compose up -d --build
```

---

## API 一览

| 模块 | 端点 | 方法 | 权限 |
|------|------|------|------|
| 认证 | `/api/auth/login-json` | POST | 公开 |
| 认证 | `/api/auth/me` | GET | 已登录 |
| 用户 | `/api/users` | GET/POST | admin |
| 比赛 | `/api/competitions` | GET/POST | 已登录 |
| 教师参赛 | `/api/teacher-competitions?mine=true` | GET | 已登录 |
| 指导学生 | `/api/student-competitions?mine=true` | GET | 已登录 |
| 建设项目 | `/api/projects/{id}` | GET | 已登录 |
| 项目关联 | `/api/projects/{id}/competitions` | POST | 已登录 |
| 参考项目 | `/api/reference-projects/import` | POST | 已登录 |
| 提升 | `/api/reference-projects/{id}/promote` | POST | 已登录 |
| 统计 | `/api/stats/dashboard` | GET | 已登录 |

完整 Swagger 文档启动后端后访问 `/docs`。

---

## 常见问题

**Q: 忘记 admin 密码怎么办？**
A: 在服务器上执行 `docker exec -it competition-backend bash`，然后运行 Python 重置脚本（进入 Python 后）：

```python
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User
db = SessionLocal()
u = db.query(User).filter(User.username=='admin').first()
u.password_hash = hash_password('新密码')
db.commit()
```

**Q: 如何修改默认端口？**
A: 编辑 `deploy/docker-compose.yml`，把 `frontend` 服务的 `"80:80"` 改为 `"8080:80"` 即可。

**Q: 数据如何迁移到新服务器？**
A: 在旧服务器执行 `docker exec competition-postgres pg_dump -U competition competition_db > dump.sql`，把 `dump.sql` 传到新服务器，再执行 `docker exec -i competition-postgres psql -U competition -d competition_db < dump.sql`。
