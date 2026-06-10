import mysql.connector
from mysql.connector import Error
import os
from dotenv import load_dotenv

load_dotenv()

try:
    connection = mysql.connector.connect(
        host=os.getenv('MYSQL_HOST', 'localhost'),
        port=int(os.getenv('MYSQL_PORT', '3306')),
        user=os.getenv('MYSQL_USER', 'root'),
        password=os.getenv('MYSQL_PASSWORD', '123456'),
        database=os.getenv('MYSQL_DATABASE', 'huajuan_zhipi')
    )
    
    if connection.is_connected():
        print("MySQL连接成功")
        
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT user_id, username FROM users WHERE username = 'teacher'")
        user = cursor.fetchone()
        
        if user:
            print(f"查询到用户: {user}")
        else:
            print("未查询到用户")
        
        cursor.close()
        connection.close()
        
except Error as e:
    print(f"MySQL连接失败: {e}")