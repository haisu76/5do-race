"""全局中间件：访问白名单拦截 + 写操作审计日志。"""
import json
import logging
from typing import Any, Dict, List, Optional

import anyio
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from app.core.config import settings
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.models.operation_log import OperationLog
from app.models.user import User
from app.services import ip_whitelist

logger = logging.getLogger(__name__)

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# 接口路径首段 -> 业务模块名称（用于操作日志筛选与展示）
MODULE_LABELS: Dict[str, str] = {
    "auth": "登录认证",
    "users": "用户管理",
    "competitions": "教师赛事",
    "teacher-competitions": "教师参赛",
    "student-competitions": "学生参赛",
    "students": "学生档案",
    "teacher-profiles": "教师档案",
    "projects": "建设项目",
    "reference-projects": "参考项目",
    "recommended-competitions": "优选赛事",
    "competition-library": "备选赛事",
    "auto-search": "发现比赛",
    "ai-import": "智能导入",
    "settings": "系统设置",
    "ip-whitelist": "访问白名单",
    "backups": "数据备份",
    "operation-logs": "操作日志",
    "stats": "统计报表",
}

SENSITIVE_KEYWORDS = (
    "password",
    "passwd",
    "api_key",
    "apikey",
    "secret",
    "token",
    "authorization",
    "cookie",
    "credential",
)

# 可作为「简要对象信息」展示的字段
OBJECT_FIELDS = (
    "title",
    "name",
    "real_name",
    "username",
    "account",
    "filename",
    "key",
    "student_no",
    "email",
    "competition_id",
    "student_id",
    "teacher_id",
    "project_id",
)

MAX_LOGGED_BODY_BYTES = 32 * 1024
MAX_ACTION_LENGTH = 300


def is_sensitive_key(key: str) -> bool:
    lowered = str(key).lower()
    return any(word in lowered for word in SENSITIVE_KEYWORDS)


def sanitize_payload(value: Any, depth: int = 0) -> Any:
    """递归剔除密码 / 密钥 / Token 等敏感字段，其余仅保留标量值。"""
    if depth > 3:
        return "…"
    if isinstance(value, dict):
        cleaned: Dict[str, Any] = {}
        for key, item in value.items():
            if is_sensitive_key(key):
                continue
            cleaned[str(key)] = sanitize_payload(item, depth + 1)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [sanitize_payload(item, depth + 1) for item in value[:10]]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def build_action(path: str, payload: Optional[Dict[str, Any]], method: str) -> str:
    """生成简要对象信息，例如「title=人工智能大赛」。"""
    parts: List[str] = []
    if isinstance(payload, dict):
        for field in OBJECT_FIELDS:
            if field in payload:
                text = str(payload[field] if payload[field] is not None else "").strip()
                if not text:
                    continue
                if len(text) > 60:
                    text = text[:60] + "…"
                parts.append(f"{field}={text}")
                break
    segments = [seg for seg in path.strip("/").split("/") if seg]
    if len(segments) >= 3 and segments[-1].isdigit():
        parts.append(f"记录ID={segments[-1]}")
    if not parts:
        parts.append(path)
    return (" ".join(parts))[:MAX_ACTION_LENGTH]


def module_of(path: str) -> str:
    """取接口路径首段作为业务模块标识（如 users / backups），展示名称由前端映射。"""
    segments = [seg for seg in path.strip("/").split("/") if seg]
    if segments and segments[0] == settings.API_PREFIX.strip("/"):
        segments = segments[1:]
    if not segments:
        return "other"
    return segments[0]


def _cors_headers(request: Request) -> Dict[str, str]:
    origin = request.headers.get("origin")
    if not origin:
        return {}
    allowed = settings.cors_origins_list
    if "*" in allowed or origin in allowed:
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Vary": "Origin",
        }
    return {}


def _deny_response(request: Request, client_ip: str) -> Response:
    message = (
        f"您的 IP（{client_ip or '未知'}）不在平台访问白名单内，访问已被拒绝。"
        "如需访问请联系管理员将该 IP 加入白名单。"
    )
    headers = _cors_headers(request)
    accepts_html = "text/html" in (request.headers.get("accept") or "")
    is_api = request.url.path.startswith(settings.API_PREFIX)
    if is_api or not accepts_html:
        return JSONResponse(
            status_code=403,
            content={"detail": message, "code": "IP_NOT_ALLOWED", "ip": client_ip},
            headers=headers,
        )
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>访问被拒绝</title>
<style>
  body {{ margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center;
         font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;
         background: #f6f4ef; color: #1f2733; }}
  .card {{ max-width: 520px; padding: 40px 44px; background: #fff; border-radius: 16px;
          box-shadow: 0 18px 48px -28px rgba(15, 27, 41, .45); }}
  .mark {{ width: 44px; height: 44px; border-radius: 12px; background: #9c3536; color: #fff;
          display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; }}
  h1 {{ font-size: 20px; margin: 18px 0 10px; }}
  p {{ margin: 0 0 10px; font-size: 13.5px; line-height: 1.85; color: #4a5568; }}
  code {{ background: #f1efe9; padding: 2px 6px; border-radius: 5px; font-size: 12.5px; }}
</style>
</head>
<body>
  <div class="card">
    <div class="mark">!</div>
    <h1>访问被拒绝</h1>
    <p>{message}</p>
    <p>当前来源 IP：<code>{client_ip or '未知'}</code></p>
    <p>管理员可在「系统设置 → 平台访问白名单」中添加该 IP 或网段。</p>
    <p>若管理员本人被误拦：SSH 登录服务器，在 <code>/opt/competition</code> 下执行
       <code>docker exec competition-backend python -c "from app.db.session import SessionLocal; from app.services import settings_service; db=SessionLocal(); settings_service.set_setting(db,'ip_whitelist_enabled','false')"</code>
       即可临时关闭白名单。</p>
  </div>
</body>
</html>"""
    return HTMLResponse(status_code=403, content=html, headers=headers)


class IPWhitelistMiddleware(BaseHTTPMiddleware):
    """启用白名单后，仅允许列表内 IP / 网段访问（回环地址始终放行）。"""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        try:
            enabled, networks = ip_whitelist.get_cached_rules()
        except Exception:
            logger.exception("白名单校验异常，本次请求放行")
            return await call_next(request)

        if not enabled:
            return await call_next(request)

        client_ip = ip_whitelist.get_client_ip(request)
        if ip_whitelist.is_allowed(client_ip, networks):
            return await call_next(request)

        logger.warning("IP %s 不在访问白名单内，已拒绝 %s %s", client_ip, request.method, request.url.path)
        return _deny_response(request, client_ip)


def _resolve_operator(db, path: str, authorization: Optional[str], payload: Optional[dict]):
    """优先用登录 Token 解析操作人；登录接口退化为读取请求体中的用户名。"""
    if authorization and authorization.lower().startswith("bearer "):
        user_id = decode_access_token(authorization.split(" ", 1)[1].strip())
        if user_id is not None:
            user = db.query(User).filter(User.id == int(user_id)).first()
            if user is not None:
                return user.id, user.username, user.name
    if isinstance(payload, dict):
        username = str(payload.get("username") or payload.get("account") or "").strip()
        if username and "/auth/" in path:
            user = db.query(User).filter(User.username == username).first()
            if user is not None:
                return user.id, user.username, user.name
            return None, username, None
    return None, None, None


def _write_log(entry: Dict[str, Any]) -> None:
    db = SessionLocal()
    try:
        db.add(OperationLog(**entry))
        db.commit()
    except Exception:
        logger.exception("写入操作日志失败")
        db.rollback()
    finally:
        db.close()


class OperationLogMiddleware(BaseHTTPMiddleware):
    """记录所有写操作（POST / PUT / PATCH / DELETE）。"""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method not in WRITE_METHODS:
            return await call_next(request)

        payload: Optional[dict] = None
        content_type = (request.headers.get("content-type") or "").lower()
        try:
            body = await request.body()
            if body and len(body) <= MAX_LOGGED_BODY_BYTES:
                if "application/json" in content_type:
                    parsed = json.loads(body.decode("utf-8", errors="ignore"))
                    if isinstance(parsed, dict):
                        payload = sanitize_payload(parsed)
                elif "application/x-www-form-urlencoded" in content_type:
                    from urllib.parse import parse_qsl

                    payload = {
                        key: value if not is_sensitive_key(key) else "***"
                        for key, value in parse_qsl(body.decode("utf-8", errors="ignore"))
                    }
        except Exception:
            payload = None

        response: Optional[Response] = None
        error: Optional[Exception] = None
        try:
            response = await call_next(request)
            return response
        except Exception as exc:  # 交给上层异常处理，但仍记录失败
            error = exc
            raise
        finally:
            status_code = response.status_code if response is not None else 500
            client_ip = ip_whitelist.get_client_ip(request)
            path = request.url.path
            entry = {
                "method": request.method,
                "path": path[:300],
                "module": module_of(path),
                "action": build_action(path, payload, request.method),
                "status_code": status_code,
                "result": "success" if status_code < 400 else "failed",
                "ip": client_ip,
            }
            db = SessionLocal()
            try:
                user_id, username, name = _resolve_operator(
                    db, path, request.headers.get("authorization"), payload
                )
            except Exception:
                logger.exception("解析操作人失败")
                user_id, username, name = None, None, None
            finally:
                db.close()
            entry.update({"user_id": user_id, "operator": username, "operator_name": name})
            if payload is None:
                entry["action"] = build_action(path, None, request.method)
            await anyio.to_thread.run_sync(_write_log, entry)
            if error is not None:
                logger.debug("写操作异常 %s %s: %s", request.method, path, error)
