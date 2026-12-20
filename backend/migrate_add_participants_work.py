"""一次性脚本：移除 sort_order，新增 participants 和 work_name 字段"""
import sqlite3

db_path = r'd:\5do竞赛项目管理平台\backend\competition.db'
conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.execute("PRAGMA table_info(competitions)")
cols = [r[1] for r in cur.fetchall()]
print('Existing columns:', cols)

if 'participants' not in cols:
    cur.execute('ALTER TABLE competitions ADD COLUMN participants VARCHAR(500)')
    print('Added participants')
else:
    print('participants already exists')

if 'work_name' not in cols:
    cur.execute('ALTER TABLE competitions ADD COLUMN work_name VARCHAR(200)')
    print('Added work_name')
else:
    print('work_name already exists')

conn.commit()
conn.close()
print('Done')
