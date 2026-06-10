import mysql.connector
import os
from dotenv import load_dotenv
import hashlib

load_dotenv()

cnx = mysql.connector.connect(
    host=os.getenv('MYSQL_HOST', 'localhost'),
    port=int(os.getenv('MYSQL_PORT', '3306')),
    user=os.getenv('MYSQL_USER', 'root'),
    password=os.getenv('MYSQL_PASSWORD', '123456'),
    database=os.getenv('MYSQL_DATABASE', 'huajuan_zhipi')
)
cursor = cnx.cursor(dictionary=True)
cursor.execute('SELECT user_id, username, password FROM users')
users = cursor.fetchall()

print("数据库中的用户:")
for u in users:
    print(f"user_id: {u['user_id']}, username: {u['username']}, password: {u['password']}")

print(f"\n123456的MD5哈希值: {hashlib.md5('123456'.encode()).hexdigest()}")

cursor.close()
cnx.close()