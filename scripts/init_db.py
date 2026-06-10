import mysql.connector
from mysql.connector import errorcode
import os
import hashlib
import json
from dotenv import load_dotenv

load_dotenv()

DATABASE_NAME = os.getenv('MYSQL_DATABASE', 'huajuan_zhipi')

TABLES = {
    'users': (
        "CREATE TABLE IF NOT EXISTS users ("
        "  user_id VARCHAR(50) PRIMARY KEY,"
        "  username VARCHAR(100) NOT NULL,"
        "  password VARCHAR(100) NOT NULL,"
        "  role ENUM('teacher', 'student') NOT NULL,"
        "  class_name VARCHAR(100) DEFAULT '',"
        "  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,"
        "  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
        "  INDEX idx_username (username),"
        "  INDEX idx_role (role)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'homeworks': (
        "CREATE TABLE IF NOT EXISTS homeworks ("
        "  homework_id VARCHAR(50) PRIMARY KEY,"
        "  title VARCHAR(200) NOT NULL,"
        "  subject VARCHAR(100) NOT NULL,"
        "  description TEXT,"
        "  questions JSON,"
        "  max_score INT DEFAULT 100,"
        "  deadline VARCHAR(20),"
        "  status VARCHAR(20) DEFAULT 'active',"
        "  created_by VARCHAR(50),"
        "  created_at VARCHAR(20),"
        "  course_id VARCHAR(50) DEFAULT NULL,"
        "  chapter_id VARCHAR(50) DEFAULT NULL,"
        "  section_id VARCHAR(50) DEFAULT NULL,"
        "  class_id VARCHAR(50) DEFAULT NULL,"
        "  INDEX idx_created_by (created_by),"
        "  INDEX idx_status (status),"
        "  INDEX idx_course_id (course_id)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'submissions': (
        "CREATE TABLE IF NOT EXISTS submissions ("
        "  submission_id VARCHAR(50) PRIMARY KEY,"
        "  homework_id VARCHAR(50) NOT NULL,"
        "  student_id VARCHAR(50) NOT NULL,"
        "  answers JSON,"
        "  submission_time VARCHAR(20),"
        "  status VARCHAR(20) DEFAULT 'submitted',"
        "  score INT DEFAULT 0,"
        "  feedback TEXT,"
        "  ai_analysis TEXT,"
        "  file_path VARCHAR(500) DEFAULT NULL,"
        "  file_type VARCHAR(50) DEFAULT NULL,"
        "  INDEX idx_homework_id (homework_id),"
        "  INDEX idx_student_id (student_id),"
        "  INDEX idx_status (status)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'wrong_book': (
        "CREATE TABLE IF NOT EXISTS wrong_book ("
        "  item_id VARCHAR(50) PRIMARY KEY,"
        "  student_id VARCHAR(50) NOT NULL,"
        "  homework_id VARCHAR(50),"
        "  question_id VARCHAR(50),"
        "  question_content TEXT,"
        "  student_answer TEXT,"
        "  correct_answer TEXT,"
        "  error_type VARCHAR(100),"
        "  error_analysis TEXT,"
        "  collection_time VARCHAR(20),"
        "  review_status VARCHAR(20) DEFAULT 'pending',"
        "  INDEX idx_student_id (student_id),"
        "  INDEX idx_review_status (review_status)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'knowledge_points': (
        "CREATE TABLE IF NOT EXISTS knowledge_points ("
        "  point_id VARCHAR(50) PRIMARY KEY,"
        "  name VARCHAR(200) NOT NULL,"
        "  subject VARCHAR(100),"
        "  chapter VARCHAR(200),"
        "  textbook_location VARCHAR(200),"
        "  courseware_location VARCHAR(200),"
        "  related_questions JSON,"
        "  INDEX idx_subject (subject)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'knowledge_docs': (
        "CREATE TABLE IF NOT EXISTS knowledge_docs ("
        "  doc_id VARCHAR(50) PRIMARY KEY,"
        "  title VARCHAR(200) NOT NULL,"
        "  file_name VARCHAR(200),"
        "  file_path VARCHAR(500),"
        "  file_type VARCHAR(50),"
        "  file_size INT DEFAULT 0,"
        "  category VARCHAR(100),"
        "  course VARCHAR(200) DEFAULT '',"
        "  created_at VARCHAR(20),"
        "  vectorized BOOLEAN DEFAULT FALSE,"
        "  vector_status VARCHAR(20) DEFAULT 'pending',"
        "  INDEX idx_category (category)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'collections': (
        "CREATE TABLE IF NOT EXISTS collections ("
        "  collection_id VARCHAR(50) PRIMARY KEY,"
        "  student_id VARCHAR(50) NOT NULL,"
        "  point_id VARCHAR(50),"
        "  knowledge_point VARCHAR(200),"
        "  source_homework VARCHAR(200),"
        "  source_score INT DEFAULT 0,"
        "  master_status VARCHAR(20) DEFAULT 'reviewing',"
        "  collection_time VARCHAR(20),"
        "  view_count INT DEFAULT 0,"
        "  INDEX idx_student_id (student_id)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'standards': (
        "CREATE TABLE IF NOT EXISTS standards ("
        "  standard_id VARCHAR(50) PRIMARY KEY,"
        "  homework_id VARCHAR(50) NOT NULL,"
        "  file_path VARCHAR(500),"
        "  file_type VARCHAR(50),"
        "  upload_time VARCHAR(20),"
        "  scoring_rules JSON,"
        "  INDEX idx_homework_id (homework_id)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'courses': (
        "CREATE TABLE IF NOT EXISTS courses ("
        "  course_id VARCHAR(50) PRIMARY KEY,"
        "  course_name VARCHAR(200) NOT NULL,"
        "  course_code VARCHAR(50),"
        "  teacher_id VARCHAR(50),"
        "  subject VARCHAR(100),"
        "  chapters JSON,"
        "  INDEX idx_teacher_id (teacher_id)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'grading_records': (
        "CREATE TABLE IF NOT EXISTS grading_records ("
        "  task_id VARCHAR(50) PRIMARY KEY,"
        "  subject VARCHAR(100),"
        "  title VARCHAR(200),"
        "  score INT DEFAULT 0,"
        "  max_score INT DEFAULT 100,"
        "  date VARCHAR(20),"
        "  INDEX idx_date (date)"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
    'user_settings': (
        "CREATE TABLE IF NOT EXISTS user_settings ("
        "  user_id VARCHAR(50) PRIMARY KEY,"
        "  real_name VARCHAR(100) DEFAULT '',"
        "  email VARCHAR(200) DEFAULT '',"
        "  phone VARCHAR(50) DEFAULT '',"
        "  avatar VARCHAR(500) DEFAULT '',"
        "  auto_grade BOOLEAN DEFAULT TRUE,"
        "  low_confidence_flag BOOLEAN DEFAULT TRUE,"
        "  auto_notify_student BOOLEAN DEFAULT TRUE,"
        "  confidence_threshold INT DEFAULT 75,"
        "  notify_homework_submit BOOLEAN DEFAULT TRUE,"
        "  notify_grade_done BOOLEAN DEFAULT TRUE,"
        "  notify_deadline BOOLEAN DEFAULT TRUE,"
        "  notify_system BOOLEAN DEFAULT FALSE,"
        "  notify_grade_result BOOLEAN DEFAULT TRUE,"
        "  notify_deadline_remind BOOLEAN DEFAULT TRUE,"
        "  notify_wrongbook_review BOOLEAN DEFAULT TRUE,"
        "  notify_new_courseware BOOLEAN DEFAULT FALSE,"
        "  default_difficulty INT DEFAULT 3,"
        "  questions_per_practice INT DEFAULT 5,"
        "  updated_at VARCHAR(20) DEFAULT ''"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    ),
}

SAMPLE_DATA = {
    'users': [
        ("teacher1", "张老师", hashlib.md5("123456".encode()).hexdigest(), "teacher", "管理科学2301班"),
        ("teacher2", "李老师", hashlib.md5("123456".encode()).hexdigest(), "teacher", "管理科学2302班"),
        ("student1", "塔塔同学", hashlib.md5("123456".encode()).hexdigest(), "student", "管理科学2301班"),
        ("student2", "小明同学", hashlib.md5("123456".encode()).hexdigest(), "student", "管理科学2301班"),
        ("student3", "小红同学", hashlib.md5("123456".encode()).hexdigest(), "student", "管理科学2302班"),
    ],
}


def init_database():
    config = {
        'user': os.getenv('MYSQL_USER', 'root'),
        'password': os.getenv('MYSQL_PASSWORD', '123456'),
        'host': os.getenv('MYSQL_HOST', 'localhost'),
        'port': int(os.getenv('MYSQL_PORT', '3306'))
    }

    try:
        cnx = mysql.connector.connect(**config)
        cursor = cnx.cursor()

        try:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DATABASE_NAME}")
            print(f"数据库 {DATABASE_NAME} 创建成功")
        except mysql.connector.Error as err:
            print(f"创建数据库失败: {err}")
            return False

        cursor.execute(f"USE {DATABASE_NAME}")

        for table_name, create_stmt in TABLES.items():
            try:
                cursor.execute(create_stmt)
                print(f"表 {table_name} 创建成功")
            except mysql.connector.Error as err:
                if err.errno == errorcode.ER_TABLE_EXISTS_ERROR:
                    print(f"表 {table_name} 已存在")
                else:
                    print(f"创建表 {table_name} 失败: {err}")

        # 插入示例数据
        for table_name, rows in SAMPLE_DATA.items():
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            if count == 0:
                if table_name == 'users':
                    insert_stmt = (
                        "INSERT INTO users (user_id, username, password, role, class_name) "
                        "VALUES (%s, %s, %s, %s, %s)"
                    )
                    cursor.executemany(insert_stmt, rows)
                    cnx.commit()
                    print(f"插入 {len(rows)} 条 users 数据")

        cursor.close()
        cnx.close()
        print("数据库初始化完成！")
        return True

    except mysql.connector.Error as err:
        print(f"数据库连接失败: {err}")
        print("提示：请确保 MySQL 服务已启动，并在 .env 文件中配置正确的数据库连接参数。")
        print("示例 .env 配置：")
        print("  MYSQL_HOST=localhost")
        print("  MYSQL_PORT=3306")
        print("  MYSQL_USER=root")
        print("  MYSQL_PASSWORD=123456")
        print("  MYSQL_DATABASE=huajuan_zhipi")
        return False


def migrate_json_to_mysql():
    """将 data/ 目录下的 JSON 文件数据迁移到 MySQL"""
    config = {
        'user': os.getenv('MYSQL_USER', 'root'),
        'password': os.getenv('MYSQL_PASSWORD', '123456'),
        'host': os.getenv('MYSQL_HOST', 'localhost'),
        'port': int(os.getenv('MYSQL_PORT', '3306')),
        'database': DATABASE_NAME,
        'charset': 'utf8mb4'
    }

    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
    
    # JSON 文件到 MySQL 表的映射
    file_table_map = {
        'users.json': 'users',
        'homework.json': 'homeworks',
        'submissions.json': 'submissions',
        'wrong_book.json': 'wrong_book',
        'knowledge.json': 'knowledge_points',
        'knowledge_docs.json': 'knowledge_docs',
        'collections.json': 'collections',
        'standards.json': 'standards',
        'courses.json': 'courses',
        'grading_records.json': 'grading_records',
        'settings.json': 'user_settings',
    }

    try:
        cnx = mysql.connector.connect(**config)
        cursor = cnx.cursor()

        for filename, table_name in file_table_map.items():
            filepath = os.path.join(data_dir, filename)
            if not os.path.exists(filepath):
                print(f"跳过 {filename}：文件不存在")
                continue

            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if not data:
                print(f"跳过 {filename}：无数据")
                continue

            # 清空旧数据
            cursor.execute(f"DELETE FROM {table_name}")
            
            if not isinstance(data, list):
                data = [data]

            migrated = 0
            for item in data:
                if not isinstance(item, dict):
                    continue
                
                # JSON 字段序列化
                for key, value in item.items():
                    if isinstance(value, (list, dict)):
                        item[key] = json.dumps(value, ensure_ascii=False)
                    elif isinstance(value, bool):
                        item[key] = 1 if value else 0

                columns = ', '.join(item.keys())
                placeholders = ', '.join(['%s'] * len(item))
                values = list(item.values())
                
                try:
                    sql = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
                    cursor.execute(sql, values)
                    migrated += 1
                except mysql.connector.Error as e:
                    print(f"插入 {table_name} 失败 [{item.get(list(item.keys())[0], '?')}]: {e}")

            cnx.commit()
            print(f"{filename} → {table_name}: 迁移 {migrated} 条记录")

        cursor.close()
        cnx.close()
        print("\n数据迁移完成！")
        return True

    except mysql.connector.Error as err:
        print(f"数据库连接失败: {err}")
        return False


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == '--migrate':
        migrate_json_to_mysql()
    else:
        init_database()
