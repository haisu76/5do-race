"""使用 Python urllib 模拟前端调用 API，验证编码"""
import urllib.request
import urllib.error
import json

BASE = "http://127.0.0.1:8001"

# 1. 登录
login_data = json.dumps({"username": "admin", "password": "admin123"}).encode("utf-8")
req = urllib.request.Request(
    f"{BASE}/api/auth/login-json",
    data=login_data,
    headers={"Content-Type": "application/json; charset=utf-8"},
    method="POST",
)
resp = urllib.request.urlopen(req)
token = json.loads(resp.read().decode("utf-8"))["access_token"]
print("登录成功")

# 2. 创建比赛
create_data = json.dumps({
    "title": "全国大学生物联网设计竞赛",
    "organizer": "教育部",
    "type": "作品赛",
    "level": "国家级",
    "sort_order": 1,
    "weight": 9
}, ensure_ascii=False).encode("utf-8")
req = urllib.request.Request(
    f"{BASE}/api/competitions",
    data=create_data,
    headers={
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Bearer {token}",
    },
    method="POST",
)
resp = urllib.request.urlopen(req)
created = json.loads(resp.read().decode("utf-8"))
print("创建成功:", created)

# 3. 查询列表
req = urllib.request.Request(
    f"{BASE}/api/competitions",
    headers={"Authorization": f"Bearer {token}"},
)
resp = urllib.request.urlopen(req)
listed = json.loads(resp.read().decode("utf-8"))
print(f"列表共 {len(listed)} 条")
for item in listed:
    print(f"  [{item['id']}] {item['title']} - {item['level']} - 序号:{item['sort_order']} 权重:{item['weight']}")
