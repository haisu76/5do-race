"""检查数据库内容"""
import sqlite3

db_path = r'd:\5do竞赛项目管理平台\backend\competition.db'
conn = sqlite3.connect(db_path)
conn.text_factory = bytes  # see raw bytes
cur = conn.cursor()
cur.execute("SELECT id, title, type, level, sort_order, weight FROM competitions")
for row in cur.fetchall():
    print(row)
conn.close()

print("\n--- With UTF-8 decoding ---")
conn = sqlite3.connect(db_path)
cur = conn.cursor()
cur.execute("SELECT id, title, type, level, sort_order, weight FROM competitions")
for row in cur.fetchall():
    print(row)
conn.close()
