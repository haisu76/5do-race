"""迁移脚本：为 student_competitions 表添加 status 字段"""
import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), "competition.db")
if not os.path.exists(db_path):
    print("数据库文件不存在，跳过")
    exit()

conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.execute("PRAGMA table_info(student_competitions)")
cols = [c[1] for c in cur.fetchall()]

if "status" not in cols:
    cur.execute("ALTER TABLE student_competitions ADD COLUMN status VARCHAR(20) DEFAULT '待报名'")
    print("✓ 已添加 status 字段")
else:
    print("status 字段已存在，跳过")

conn.commit()
conn.close()
print("迁移完成！")