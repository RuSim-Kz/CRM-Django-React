import sqlite3
conn = sqlite3.connect('db.sqlite3')
cur = conn.cursor()
cur.execute("SELECT chat_id, user_id, platform, name FROM messaging_chat WHERE platform IN ('whatsapp', 'avito')")
for row in cur.fetchall():
    print(row)
conn.close()