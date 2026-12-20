"""一次性脚本：添加 preliminary_date / final_date 字段"""
import sqlite3

db_path = r'd:\5do竞赛项目管理平台\backend\competition.db'
conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.execute("PRAGMA table_info(competitions)")
cols = [r[1] for r in cur.fetchall()]
print('Existing columns:', cols)

if 'preliminary_date' not in cols:
    cur.execute('ALTER TABLE competitions ADD COLUMN preliminary_date DATE')
    print('Added preliminary_date')
else:
    print('preliminary_date already exists')

if 'final_date' not in cols:
    cur.execute('ALTER TABLE competitions ADD COLUMN final_date DATE')
    print('Added final_date')
else:
    print('final_date already exists')

conn.commit()
conn.close()
print('Done')