"""一次性脚本：给 competitions 表添加新字段"""
import sqlite3

db_path = r'd:\5do竞赛项目管理平台\backend\competition.db'
conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.execute("PRAGMA table_info(competitions)")
cols = [r[1] for r in cur.fetchall()]
print('Existing columns:', cols)

if 'sort_order' not in cols:
    cur.execute('ALTER TABLE competitions ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0')
    print('Added sort_order')
else:
    print('sort_order already exists')

if 'weight' not in cols:
    cur.execute('ALTER TABLE competitions ADD COLUMN weight INTEGER NOT NULL DEFAULT 5')
    print('Added weight')
else:
    print('weight already exists')

# 创建新索引
cur.execute("CREATE INDEX IF NOT EXISTS ix_comp_sort_order ON competitions(sort_order)")

conn.commit()
conn.close()
print('Done')
