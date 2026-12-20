# API 文档

完整 API 由 FastAPI 自动生成，启动后端后访问：
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## 认证

所有需要权限的接口必须在 Header 中携带：

```
Authorization: Bearer <access_token>
```

登录获取 token：

```http
POST /api/auth/login-json
Content-Type: application/json

{
  "username": "admin",
  "password": "admin123"
}
```

返回：
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "user": { "id": 1, "username": "admin", "name": "...", "role": "admin", ... }
}
```

## 核心端点

### 比赛
- `GET /api/competitions?type=CTF&level=国家级&keyword=...` - 列表（支持筛选）
- `POST /api/competitions` - 新增
- `GET /api/competitions/{id}` - 详情
- `PUT /api/competitions/{id}` - 更新
- `DELETE /api/competitions/{id}` - 删除

### 教师参赛
- `GET /api/teacher-competitions?mine=true` - 我的参赛
- `GET /api/teacher-competitions?user_id={uid}` - 某教师参赛
- `POST /api/teacher-competitions` - 新增
- `PUT /api/teacher-competitions/{id}` - 更新
- `DELETE /api/teacher-competitions/{id}` - 删除

### 指导学生
- `GET /api/student-competitions?mine=true` - 我指导的
- `POST /api/student-competitions` - 新增（含学生名单）
- `PUT /api/student-competitions/{id}` - 更新
- `DELETE /api/student-competitions/{id}` - 删除

### 建设项目
- `GET /api/projects` - 列表
- `GET /api/projects/{id}` - 详情（含迭代历史）
- `POST /api/projects` - 新增
- `POST /api/projects/{id}/competitions` - 关联到比赛
- `DELETE /api/projects/{id}/competitions/{link_id}` - 解除关联

### 参考项目
- `GET /api/reference-projects?attention_level=2&attention_min=1&sort=attention` - 列表（`attention_level` 精确筛选 0-3 星，`attention_min` 下限筛选，`sort` 可选 attention/created，`is_favorite` 为兼容旧参数）
- `POST /api/reference-projects` - 新增
- `POST /api/reference-projects/import` - 批量导入
- `POST /api/reference-projects/{id}/attention` - 设置关注指数（body: `{attention_level: 0-3}`，0 为取消关注）
- `POST /api/reference-projects/{id}/favorite` - 兼容旧接口，等价于 1 星关注 / 取消关注
- `POST /api/reference-projects/{id}/promote` - 提升为建设项目

### 优选赛事
- `GET /api/recommended-competitions?audience=teacher&keyword=...&type=...&is_promoted=false` - 列表（`audience` 可选：teacher/student；`is_promoted` 可选）
- `POST /api/recommended-competitions/search` - 手动搜索并入库（body: `{keyword, audience, time_range?, start_date?, end_date?}`，需已配置搜索数据源）
- `POST /api/recommended-competitions/{id}/promote` - 一键转入正式比赛库（仅管理员；返回 `{competition, recommended}`，已转入的会返回 400）
- `PUT /api/recommended-competitions/{id}` - 标记已读
- `DELETE /api/recommended-competitions/{id}` - 删除（同时解除备选赛事条目的 `recommended_id` 关联）

时间范围参数 `time_range`：`one_month`（一个月内）/ `half_year`（半年内）/ `one_year`（一年内）/ `custom`（自定义，需同时传 `start_date`、`end_date`，格式 `YYYY-MM-DD`）；不传则不过滤。
筛选口径：以报名截止时间判定，没有截止时间时用识别到的比赛日期兜底；预设范围从今天起算，自定义范围含首尾两天；未识别到日期的条目不返回。API 路径保持 `/auto-search` 不变。

优选赛事记录字段包含 `audience`、`keyword`、`provider`、`is_promoted`、`competition_id`；`level` / `type` / `deadline` 识别不到时为空，不做默认填充。

### 备选赛事
- `GET /api/competition-library` - 列表（`keyword` / `category` / `year` / `verify_status` / `sort` / `page` / `page_size`）
- `GET /api/competition-library/meta` - 筛选维度统计
- `POST /api/competition-library/transfer` - 一键转入优选赛事（body: `{ids: [1, 2]}`；按赛事名称、主办方、级别/类别、官网链接、报名截止或比赛时间、来源映射写入，`audience` 固定 `student`，来源标记为「备选赛事」；已转入的条目会跳过并在 `skipped` 中返回原因，备选赛事条目通过 `recommended_id` 关联优选赛事记录，避免重复推送）

### 优选赛事检索（需管理员）
- `GET /api/auto-search/config` - 启用状态、频率、教师/学生两套关键词、数据源状态
- `PUT /api/auto-search/config` - 更新配置（`enabled` / `frequency` / `teacher_keywords` / `student_keywords`），启用状态与频率变更会立即重建定时任务
- `GET /api/auto-search/status` - 调度器状态、下次执行时间、数据源与结果统计
- `POST /api/auto-search/run` - 立即执行一次（body: `{audience: teacher|student|both, keywords?: [], time_range?, start_date?, end_date?}`，异步执行，返回 202；时间范围口径同上）
- `GET /api/auto-search/runs?audience=&status=&limit=` - 搜索批次记录

优选赛事检索相关系统设置项（也可通过 `PUT /api/settings` 修改）：

| key | 说明 |
|-----|------|
| `auto_search_enabled` | `true` / `false`，是否启用定时比赛推荐 |
| `auto_search_frequency` | `realtime` / `daily` / `weekly` |
| `auto_search_teacher_keywords` | 教师比赛关键词（逗号分隔），留空时回退到 `search_keyword`；默认「人工智能、信创、网络安全」 |
| `auto_search_student_keywords` | 学生比赛关键词（逗号分隔）；默认「人工智能、网络安全、CTF」 |
| `search_keyword` | 原有搜索关键词，作为教师关键词的兜底 |

### 用户（仅管理员）
- `GET /api/users` - 列表
- `POST /api/users` - 新增
- `PUT /api/users/{id}` - 更新
- `DELETE /api/users/{id}` - 删除

### 统计
- `GET /api/stats/dashboard` - 仪表盘数据

## 数据模型

见 `backend/app/schemas/` 下的 Pydantic 定义，或 Swagger UI。
