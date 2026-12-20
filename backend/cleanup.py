"""清理测试数据"""
import sqlite3

db_path = r'd:\5do竞赛项目管理平台\backend\competition.db'
conn = sqlite3.connect(db_path)
cur = conn.cursor()
cur.execute("DELETE FROM competitions")
conn.commit()
conn.close()
print("Cleared competitions table")
