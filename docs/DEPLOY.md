# 部署文档

## 推荐方案：Docker Compose

适合单台云服务器（2 核 4G 及以上）。

### 准备
1. 阿里云/腾讯云/AWS 等购买云服务器
2. 安装 Docker 与 Docker Compose
3. 安全组放行 80 端口

### 部署步骤

```bash
# 1. 拉取代码
git clone <your-repo-url> /opt/competition
cd /opt/competition

# 2. 准备后端环境变量
cp backend/.env.example backend/.env
vim backend/.env  # 修改 SECRET_KEY 和 INITIAL_ADMIN_PASSWORD

# 3. 启动
cd deploy
docker-compose up -d

# 4. 查看日志
docker-compose logs -f

# 5. 验证
curl http://localhost/health  # 后端
curl http://localhost/         # 前端（应返回 HTML）
```

### 配置 HTTPS（推荐）

使用 Certbot + Nginx 单独代理：

```bash
# 安装 certbot
apt install certbot python3-certbot-nginx

# 申请证书
certbot --nginx -d your-domain.com
```

更简单的方式：使用 Caddy 自动 HTTPS，替换 docker-compose 中的 frontend 镜像为自定义 Caddy 配置。

## 数据备份

```bash
# 备份
docker exec competition-postgres pg_dump -U competition competition_db > backup_$(date +%Y%m%d).sql

# 恢复
cat backup_20260801.sql | docker exec -i competition-postgres psql -U competition -d competition_db
```

## 升级流程

```bash
cd /opt/competition
git pull
cd deploy
docker-compose up -d --build
```

## 性能与扩展

- 单台 2 核 4G 服务器可支持 50+ 并发用户
- 数据库连接池默认 10 个连接，可在 `backend/app/db/session.py` 调整
- 前端构建产物已 gzip 压缩，nginx 提供静态文件

## 故障排查

| 问题 | 排查 |
|------|------|
| 启动报连接数据库失败 | 检查 `backend/.env` 中 DATABASE_URL，确认 postgres 容器已 healthy |
| 前端白屏 | 浏览器 F12 查看 console，可能是 API 路径不对 |
| 跨域错误 | 修改 `backend/.env` 的 `CORS_ORIGINS`，加入前端实际访问的域名 |
| 忘记密码 | 见 README "常见问题" 部分 |
