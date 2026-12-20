"""迁移脚本：为 competitions 表新增字段，并将 type 字段转为 JSON 数组格式"""
import json
import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), "competition.db")
if not os.path.exists(db_path):
    print("数据库文件不存在，跳过")
    exit()

conn = sqlite3.connect(db_path)
cur = conn.cursor()

# 获取现有列名
cur.execute("PRAGMA table_info(competitions)")
cols = {c[1] for c in cur.fetchall()}

# 1. 新增 registration_deadline
if "registration_deadline" not in cols:
    cur.execute("ALTER TABLE competitions ADD COLUMN registration_deadline DATE")
    print("✓ 已添加 registration_deadline 字段")
else:
    print("registration_deadline 字段已存在，跳过")

# 2. 新增 host
if "host" not in cols:
    cur.execute("ALTER TABLE competitions ADD COLUMN host VARCHAR(200)")
    print("✓ 已添加 host 字段")
else:
    print("host 字段已存在，跳过")

# 3. 新增 is_independent_track
if "is_independent_track" not in cols:
    cur.execute("ALTER TABLE competitions ADD COLUMN is_independent_track BOOLEAN NOT NULL DEFAULT 0")
    print("✓ 已添加 is_independent_track 字段")
else:
    print("is_independent_track 字段已存在，跳过")

# 4. 新增 session
if "session" not in cols:
    cur.execute("ALTER TABLE competitions ADD COLUMN session VARCHAR(50)")
    print("✓ 已添加 session 字段")
else:
    print("session 字段已存在，跳过")

# 4. 将已有的 type 字段值从普通文本转为 JSON 数组格式
cur.execute("SELECT id, type FROM competitions WHERE type IS NOT NULL AND type != ''")
rows = cur.fetchall()
updated = 0
for row_id, raw_type in rows:
    # 检查是否已经是 JSON 数组格式
    try:
        parsed = json.loads(raw_type)
        if isinstance(parsed, list):
            continue  # 已经是 JSON 数组，跳过
    except (json.JSONDecodeError, TypeError):
        pass
    # 转为 JSON 数组
    new_type = json.dumps([raw_type], ensure_ascii=False)
    cur.execute("UPDATE competitions SET type = ? WHERE id = ?", (new_type, row_id))
    updated += 1

if updated:
    print(f"✓ 已转换 {updated} 条记录的 type 字段为 JSON 数组格式")
else:
    print("type 字段无需转换，跳过")

conn.commit()
conn.close()
print("迁移完成！")