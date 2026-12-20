"""迁移脚本：为 reference_projects 表添加 source_date 字段"""
import sqlite3, os

db_path = os.path.join(os.path.dirname(__file__), "competition.db")
if not os.path.exists(db_path):
    print("数据库文件不存在，跳过")
    exit()

conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.execute("PRAGMA table_info(reference_projects)")
cols = [c[1] for c in cur.fetchall()]

if "source_date" not in cols:
    cur.execute("ALTER TABLE reference_projects ADD COLUMN source_date VARCHAR(50) DEFAULT NULL")
    print("✓ 已添加 source_date 字段")
else:
    print("source_date 字段已存在，跳过")

conn.commit()
conn.close()
print("迁移完成！")