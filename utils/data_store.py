import json
import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
import hashlib
import jwt

try:
    import mysql.connector
    from mysql.connector import Error
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False

from utils.paths import data_file

# 所有数据文件路径（基于项目根目录的绝对路径，跨平台安全）
DATA_FILE = data_file('grading_records')
USERS_FILE = data_file('users')
HOMEWORK_FILE = data_file('homework')
SUBMISSIONS_FILE = data_file('submissions')
WRONG_BOOK_FILE = data_file('wrong_book')
COLLECTIONS_FILE = data_file('collections')
KNOWLEDGE_FILE = data_file('knowledge')
KNOWLEDGE_DOCS_FILE = data_file('knowledge_docs')
STANDARDS_FILE = data_file('standards')
COURSES_FILE = data_file('courses')
SETTINGS_FILE = data_file('settings')

SECRET_KEY = "huajuan_zhipi_secret_key_2026"
ALGORITHM = "HS256"

class MySQLConnection:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._connection = None
        return cls._instance
    
    def get_connection(self):
        if self._connection is None or not self._connection.is_connected():
            self._connect()
        return self._connection
    
    def _connect(self):
        try:
            self._connection = mysql.connector.connect(
                host=os.getenv('MYSQL_HOST', 'localhost'),
                port=int(os.getenv('MYSQL_PORT', '3306')),
                user=os.getenv('MYSQL_USER', 'root'),
                password=os.getenv('MYSQL_PASSWORD', '123456'),
                database=os.getenv('MYSQL_DATABASE', 'huajuan_zhipi'),
                charset='utf8mb4'
            )
        except Error as e:
            print(f"MySQL连接失败: {e}")
            self._connection = None
    
    def close(self):
        if self._connection is not None and self._connection.is_connected():
            self._connection.close()
            self._connection = None

class User:
    def __init__(self, user_id: str, username: str, password: str, role: str, class_name: str = ""):
        self.user_id = user_id
        self.username = username
        self.password = password
        self.role = role
        self.class_name = class_name

class Homework:
    def __init__(self, homework_id: str, title: str, subject: str, description: str, 
                 questions: List[Dict], max_score: int, deadline: str, status: str, 
                 created_by: str, created_at: str, course_id: str = None, 
                 chapter_id: str = None, section_id: str = None, class_id: str = None,
                 ai_mode: str = "semi_auto", file_content: str = "",
                 file_path: str = ""):
        self.homework_id = homework_id
        self.title = title
        self.subject = subject
        self.description = description
        self.questions = questions
        self.max_score = max_score
        self.deadline = deadline
        self.status = status
        self.created_by = created_by
        self.created_at = created_at
        self.course_id = course_id
        self.chapter_id = chapter_id
        self.section_id = section_id
        self.class_id = class_id
        self.ai_mode = ai_mode
        self.file_content = file_content
        self.file_path = file_path

class Submission:
    def __init__(self, submission_id: str, homework_id: str, student_id: str, 
                 answers: List[Dict], submission_time: str, status: str, 
                 score: int = 0, feedback: str = "", ai_analysis: str = "",
                 file_path: str = None, file_type: str = None,
                 content: str = ""):
        self.submission_id = submission_id
        self.homework_id = homework_id
        self.student_id = student_id
        self.answers = answers
        self.submission_time = submission_time
        self.status = status
        self.score = score
        self.feedback = feedback
        self.ai_analysis = ai_analysis
        self.file_path = file_path
        self.file_type = file_type
        self.content = content  # OCR 解析后的文本内容

class WrongBookItem:
    def __init__(self, item_id: str, student_id: str, homework_id: str, question_id: str, 
                 question_content: str, student_answer: str, correct_answer: str, 
                 error_type: str, error_analysis: str, collection_time: str, review_status: str):
        self.item_id = item_id
        self.student_id = student_id
        self.homework_id = homework_id
        self.question_id = question_id
        self.question_content = question_content
        self.student_answer = student_answer
        self.correct_answer = correct_answer
        self.error_type = error_type
        self.error_analysis = error_analysis
        self.collection_time = collection_time
        self.review_status = review_status

class KnowledgePoint:
    def __init__(self, point_id: str, name: str, subject: str, chapter: str, 
                 textbook_location: str, courseware_location: str, related_questions: List[str] = []):
        self.point_id = point_id
        self.name = name
        self.subject = subject
        self.chapter = chapter
        self.textbook_location = textbook_location
        self.courseware_location = courseware_location
        self.related_questions = related_questions

class KnowledgeDoc:
    def __init__(self, doc_id: str, title: str, file_name: str, file_path: str,
                 file_type: str, file_size: int, category: str, course: str = "",
                 created_at: str = "", vectorized: bool = False, vector_status: str = "pending"):
        self.doc_id = doc_id
        self.title = title
        self.file_name = file_name
        self.file_path = file_path
        self.file_type = file_type
        self.file_size = file_size
        self.category = category
        self.course = course
        self.created_at = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.vectorized = vectorized
        self.vector_status = vector_status

class Collection:
    def __init__(self, collection_id: str, student_id: str, point_id: str, 
                 knowledge_point: str, source_homework: str, source_score: int, 
                 master_status: str, collection_time: str, view_count: int = 0):
        self.collection_id = collection_id
        self.student_id = student_id
        self.point_id = point_id
        self.knowledge_point = knowledge_point
        self.source_homework = source_homework
        self.source_score = source_score
        self.master_status = master_status
        self.collection_time = collection_time
        self.view_count = view_count

class GradingRecord:
    def __init__(self, task_id: str, subject: str, title: str, score: int, max_score: int, date: str):
        self.task_id = task_id
        self.subject = subject
        self.title = title
        self.score = score
        self.max_score = max_score
        self.date = date
        self.accuracy = (score / max_score) * 100 if max_score > 0 else 0

class StandardAnswer:
    def __init__(self, standard_id: str, homework_id: str, file_path: str, 
                 file_type: str, upload_time: str, scoring_rules: Dict = {}):
        self.standard_id = standard_id
        self.homework_id = homework_id
        self.file_path = file_path
        self.file_type = file_type
        self.upload_time = upload_time
        self.scoring_rules = scoring_rules

class UserSettings:
    """用户偏好设置数据模型 (D-15, D-16)"""
    def __init__(self, user_id: str, settings_data: Dict = None):
        self.user_id = user_id
        data = settings_data or {}
        
        # 个人信息
        self.real_name = data.get("real_name", "")
        self.email = data.get("email", "")
        self.phone = data.get("phone", "")
        self.avatar = data.get("avatar", "")
        
        # 教师批改偏好
        self.auto_grade = data.get("auto_grade", True)
        self.low_confidence_flag = data.get("low_confidence_flag", True)
        self.auto_notify_student = data.get("auto_notify_student", True)
        self.confidence_threshold = data.get("confidence_threshold", 75)
        
        # 教师通知设置
        self.notify_homework_submit = data.get("notify_homework_submit", True)
        self.notify_grade_done = data.get("notify_grade_done", True)
        self.notify_deadline = data.get("notify_deadline", True)
        self.notify_system = data.get("notify_system", False)
        
        # 学生偏好设置
        self.notify_grade_result = data.get("notify_grade_result", True)
        self.notify_deadline_remind = data.get("notify_deadline_remind", True)
        self.notify_wrongbook_review = data.get("notify_wrongbook_review", True)
        self.notify_new_courseware = data.get("notify_new_courseware", False)
        
        # 学习偏好
        self.default_difficulty = data.get("default_difficulty", 3)
        self.questions_per_practice = data.get("questions_per_practice", 5)
        self.updated_at = data.get("updated_at", "")

    def to_dict(self) -> Dict:
        return {
            "user_id": self.user_id,
            "real_name": self.real_name,
            "email": self.email,
            "phone": self.phone,
            "avatar": self.avatar,
            "auto_grade": self.auto_grade,
            "low_confidence_flag": self.low_confidence_flag,
            "auto_notify_student": self.auto_notify_student,
            "confidence_threshold": self.confidence_threshold,
            "notify_homework_submit": self.notify_homework_submit,
            "notify_grade_done": self.notify_grade_done,
            "notify_deadline": self.notify_deadline,
            "notify_system": self.notify_system,
            "notify_grade_result": self.notify_grade_result,
            "notify_deadline_remind": self.notify_deadline_remind,
            "notify_wrongbook_review": self.notify_wrongbook_review,
            "notify_new_courseware": self.notify_new_courseware,
            "default_difficulty": self.default_difficulty,
            "questions_per_practice": self.questions_per_practice,
            "updated_at": self.updated_at
        }


class DataStore:
    # MySQL → JSON 表名映射
    _MYSQL_TABLES = {
        'records': ('grading_records', 'task_id'),
        'users': ('users', 'user_id'),
        'homeworks': ('homeworks', 'homework_id'),
        'submissions': ('submissions', 'submission_id'),
        'wrong_book': ('wrong_book', 'item_id'),
        'knowledge_points': ('knowledge_points', 'point_id'),
        'knowledge_docs': ('knowledge_docs', 'doc_id'),
        'collections': ('collections', 'collection_id'),
        'standards': ('standards', 'standard_id'),
        'courses': ('courses', 'course_id'),
        'user_settings': ('user_settings', 'user_id'),
    }
    
    def __init__(self):
        self.records: List[GradingRecord] = []
        self.users: Dict[str, User] = {}
        self.homeworks: Dict[str, Homework] = {}
        self.submissions: Dict[str, Submission] = {}
        self.wrong_book: Dict[str, WrongBookItem] = {}
        self.knowledge_points: Dict[str, KnowledgePoint] = {}
        self.collections: Dict[str, Collection] = {}
        self.standards: Dict[str, StandardAnswer] = {}
        self.courses: List[Dict] = []
        self.knowledge_docs: Dict[str, KnowledgeDoc] = {}
        self.user_settings: Dict[str, UserSettings] = {}
        
        self.use_mysql = os.getenv('USE_MYSQL', 'false').lower() == 'true' and MYSQL_AVAILABLE
        if self.use_mysql:
            print("[DataStore] MySQL 模式已启用，数据将从 MySQL 读取并双写")
        
        self._load_all_data()

    def _ensure_dirs(self):
        os.makedirs("data", exist_ok=True)

    def _mysql_fetch(self, table_name: str) -> Optional[List[Dict]]:
        """从 MySQL 获取表全部数据"""
        if not self.use_mysql:
            return None
        try:
            conn = MySQLConnection().get_connection()
            if not conn:
                return None
            cursor = conn.cursor(dictionary=True)
            cursor.execute(f"SELECT * FROM {table_name}")
            rows = cursor.fetchall()
            cursor.close()
            # 反序列化 JSON 字段
            for row in rows:
                for k, v in row.items():
                    if isinstance(v, str) and (v.startswith('[') or v.startswith('{')):
                        try:
                            row[k] = json.loads(v)
                        except:
                            pass
                    elif isinstance(v, bytes):
                        row[k] = int.from_bytes(v, 'little') if len(v) == 1 else v.decode('utf-8', errors='ignore')
            return rows
        except Exception as e:
            print(f"[MySQL] 读取 {table_name} 失败: {e}")
            return None

    def _mysql_save(self, table_name: str, pk_field: str, rows: List[Dict]):
        """保存数据到 MySQL（REPLACE INTO 方式）"""
        if not self.use_mysql:
            return
        try:
            conn = MySQLConnection().get_connection()
            if not conn:
                return
            cursor = conn.cursor()
            for row in rows:
                # 序列化 JSON 字段
                clean_row = {}
                for k, v in row.items():
                    if isinstance(v, (list, dict)):
                        clean_row[k] = json.dumps(v, ensure_ascii=False)
                    elif isinstance(v, bool):
                        clean_row[k] = 1 if v else 0
                    else:
                        clean_row[k] = v
                columns = ', '.join(clean_row.keys())
                placeholders = ', '.join(['%s'] * len(clean_row))
                updates = ', '.join([f"{k}=VALUES({k})" for k in clean_row.keys() if k != pk_field])
                sql = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}"
                cursor.execute(sql, list(clean_row.values()))
            conn.commit()
            cursor.close()
        except Exception as e:
            print(f"[MySQL] 写入 {table_name} 失败: {e}")

    def _load_all_data(self):
        self._ensure_dirs()
        
        # MySQL 优先模式
        if self.use_mysql:
            # users
            rows = self._mysql_fetch('users')
            if rows:
                for row in rows:
                    self.users[row["user_id"]] = User(**row)
            # homeworks
            rows = self._mysql_fetch('homeworks')
            if rows:
                for row in rows:
                    self.homeworks[row["homework_id"]] = Homework(**row)
            # submissions
            rows = self._mysql_fetch('submissions')
            if rows:
                for row in rows:
                    self.submissions[row["submission_id"]] = Submission(**row)
            # wrong_book
            rows = self._mysql_fetch('wrong_book')
            if rows:
                for row in rows:
                    self.wrong_book[row["item_id"]] = WrongBookItem(**row)
            # knowledge_points
            rows = self._mysql_fetch('knowledge_points')
            if rows:
                for row in rows:
                    self.knowledge_points[row["point_id"]] = KnowledgePoint(**row)
            # knowledge_docs
            rows = self._mysql_fetch('knowledge_docs')
            if rows:
                for row in rows:
                    self.knowledge_docs[row["doc_id"]] = KnowledgeDoc(**row)
            # collections
            rows = self._mysql_fetch('collections')
            if rows:
                for row in rows:
                    self.collections[row["collection_id"]] = Collection(**row)
            # standards
            rows = self._mysql_fetch('standards')
            if rows:
                for row in rows:
                    self.standards[row["standard_id"]] = StandardAnswer(**row)
            # courses
            rows = self._mysql_fetch('courses')
            if rows:
                self.courses = rows
            # grading_records
            rows = self._mysql_fetch('grading_records')
            if rows:
                for row in rows:
                    self.records.append(GradingRecord(**row))
            # user_settings
            rows = self._mysql_fetch('user_settings')
            if rows:
                for row in rows:
                    uid = row.get("user_id", "")
                    if uid:
                        self.user_settings[uid] = UserSettings(uid, row)
            return
        
        # JSON 模式（默认）
        self._load_records()
        self._load_users()
        self._load_homeworks()
        self._load_submissions()
        self._load_wrong_book()
        self._load_knowledge_points()
        self._load_knowledge_docs()
        self._load_collections()
        self._load_standards()
        self._load_courses()
        self._load_settings()

    def _load_records(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for record in data:
                        self.records.append(GradingRecord(**record))
            except:
                self._init_sample_records()
        else:
            self._init_sample_records()

    def _init_sample_records(self):
        today = datetime.now()
        sample_records = [
            {"task_id": "1", "subject": "物理", "title": "电磁感应实验报告", "score": 92, "max_score": 100, "date": (today - timedelta(days=1)).strftime("%Y-%m-%d")},
            {"task_id": "2", "subject": "英语", "title": "定语从句专项练习", "score": 78, "max_score": 100, "date": (today - timedelta(days=2)).strftime("%Y-%m-%d")},
            {"task_id": "3", "subject": "数学", "title": "二次函数单元测试", "score": 85, "max_score": 100, "date": (today - timedelta(days=3)).strftime("%Y-%m-%d")},
            {"task_id": "4", "subject": "语文", "title": "古诗词默写", "score": 95, "max_score": 100, "date": (today - timedelta(days=4)).strftime("%Y-%m-%d")},
            {"task_id": "5", "subject": "化学", "title": "元素周期表测试", "score": 88, "max_score": 100, "date": (today - timedelta(days=5)).strftime("%Y-%m-%d")},
        ]
        self.records = [GradingRecord(**r) for r in sample_records]
        self._save_records()

    def _save_records(self):
        data = [{
            "task_id": r.task_id,
            "subject": r.subject,
            "title": r.title,
            "score": r.score,
            "max_score": r.max_score,
            "date": r.date
        } for r in self.records]
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('grading_records', 'task_id', data)

    def _load_users(self):
        if os.path.exists(USERS_FILE):
            try:
                with open(USERS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for user_data in data:
                        self.users[user_data["user_id"]] = User(**user_data)
            except:
                self._init_sample_users()
        else:
            self._init_sample_users()

    def _init_sample_users(self):
        sample_users = [
            {"user_id": "teacher1", "username": "张老师", "password": hashlib.md5("123456".encode()).hexdigest(), "role": "teacher", "class_name": "管理科学2301班"},
            {"user_id": "teacher2", "username": "李老师", "password": hashlib.md5("123456".encode()).hexdigest(), "role": "teacher", "class_name": "管理科学2302班"},
            {"user_id": "student1", "username": "塔塔同学", "password": hashlib.md5("123456".encode()).hexdigest(), "role": "student", "class_name": "管理科学2301班"},
            {"user_id": "student2", "username": "小明同学", "password": hashlib.md5("123456".encode()).hexdigest(), "role": "student", "class_name": "管理科学2301班"},
            {"user_id": "student3", "username": "小红同学", "password": hashlib.md5("123456".encode()).hexdigest(), "role": "student", "class_name": "管理科学2302班"},
        ]
        for user_data in sample_users:
            self.users[user_data["user_id"]] = User(**user_data)
        self._save_users()

    def _save_users(self):
        data = [{
            "user_id": u.user_id,
            "username": u.username,
            "password": u.password,
            "role": u.role,
            "class_name": u.class_name
        }         for u in self.users.values()]
        with open(USERS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('users', 'user_id', data)

    def _load_homeworks(self):
        if os.path.exists(HOMEWORK_FILE):
            try:
                with open(HOMEWORK_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for hw_data in data:
                        self.homeworks[hw_data["homework_id"]] = Homework(**hw_data)
            except:
                self._init_sample_homeworks()
        else:
            self._init_sample_homeworks()

    def _init_sample_homeworks(self):
        today = datetime.now()
        sample_homeworks = [
            {
                "homework_id": "hw001",
                "title": "高等数学：微积分第二单元测试",
                "subject": "math",
                "description": "本次作业涵盖导数、微分、积分等知识点",
                "questions": [
                    {"question_id": "q1", "type": "single", "content": "函数 f(x) = x^2 在 x=2 处的导数为：", "options": ["A. 2", "B. 4", "C. 6", "D. 8"], "score": 10, "correct_answer": "B"},
                    {"question_id": "q2", "type": "single", "content": "∫x dx 的结果是：", "options": ["A. x^2", "B. x^2/2", "C. 2x", "D. x^3/3"], "score": 10, "correct_answer": "B"},
                    {"question_id": "q3", "type": "essay", "content": "请简述导数的定义及其几何意义", "score": 20},
                    {"question_id": "q4", "type": "multiple", "content": "下列函数中，在 x=0 处可导的有：", "options": ["A. f(x) = |x|", "B. f(x) = x^2", "C. f(x) = sin(x)", "D. f(x) = 1/x"], "score": 15, "correct_answer": ["B", "C"]},
                    {"question_id": "q5", "type": "calculation", "content": "计算 ∫(0 到 1) x^2 dx 的值", "score": 15, "correct_answer": "1/3"}
                ],
                "max_score": 70,
                "deadline": (today + timedelta(days=7)).strftime("%Y-%m-%d"),
                "status": "active",
                "created_by": "teacher1",
                "created_at": today.strftime("%Y-%m-%d"),
                "course_id": "course001",
                "chapter_id": "ch002",
                "section_id": "sec003",
                "class_id": "class001"
            },
            {
                "homework_id": "hw002",
                "title": "物理：电磁感应实验报告",
                "subject": "physics",
                "description": "完成电磁感应相关实验报告",
                "questions": [
                    {"question_id": "q1", "type": "essay", "content": "简述法拉第电磁感应定律", "score": 25},
                    {"question_id": "q2", "type": "calculation", "content": "一个匝数为100的线圈，磁通量变化率为0.1Wb/s，求感应电动势", "score": 25},
                    {"question_id": "q3", "type": "essay", "content": "实验中如何验证楞次定律", "score": 25},
                    {"question_id": "q4", "type": "single", "content": "感应电流的方向由什么定律确定？", "options": ["A. 安培定律", "B. 楞次定律", "C. 欧姆定律", "D. 法拉第定律"], "score": 12.5, "correct_answer": "B"},
                    {"question_id": "q5", "type": "single", "content": "下列哪种情况会产生感应电流？", "options": ["A. 导体在匀强磁场中匀速运动", "B. 导体在匀强磁场中加速运动", "C. 线圈中磁通量发生变化", "D. 导体静止在磁场中"], "score": 12.5, "correct_answer": "C"}
                ],
                "max_score": 100,
                "deadline": (today + timedelta(days=3)).strftime("%Y-%m-%d"),
                "status": "active",
                "created_by": "teacher1",
                "created_at": (today - timedelta(days=5)).strftime("%Y-%m-%d"),
                "course_id": "course002",
                "chapter_id": "ch003",
                "section_id": "sec004",
                "class_id": "class002"
            },
            {
                "homework_id": "hw003",
                "title": "英语：定语从句专项练习",
                "subject": "english",
                "description": "定语从句专项训练",
                "questions": [
                    {"question_id": "q1", "type": "single", "content": "This is the book ____ I bought yesterday.", "options": ["A. who", "B. which", "C. what", "D. whom"], "score": 10, "correct_answer": "B"},
                    {"question_id": "q2", "type": "single", "content": "The girl ____ is standing there is my sister.", "options": ["A. which", "B. whom", "C. who", "D. what"], "score": 10, "correct_answer": "C"},
                    {"question_id": "q3", "type": "essay", "content": "用定语从句描述你最喜欢的一本书", "score": 20}
                ],
                "max_score": 40,
                "deadline": (today - timedelta(days=1)).strftime("%Y-%m-%d"),
                "status": "closed",
                "created_by": "teacher2",
                "created_at": (today - timedelta(days=10)).strftime("%Y-%m-%d"),
                "course_id": None,
                "chapter_id": None,
                "section_id": None,
                "class_id": None
            }
        ]
        for hw_data in sample_homeworks:
            self.homeworks[hw_data["homework_id"]] = Homework(**hw_data)
        self._save_homeworks()

    def _save_homeworks(self):
        data = [{
            "homework_id": h.homework_id,
            "title": h.title,
            "subject": h.subject,
            "description": h.description,
            "questions": h.questions,
            "max_score": h.max_score,
            "deadline": h.deadline,
            "status": h.status,
            "created_by": h.created_by,
            "created_at": h.created_at,
            "course_id": h.course_id,
            "chapter_id": h.chapter_id,
            "section_id": h.section_id,
            "class_id": h.class_id,
            "ai_mode": getattr(h, 'ai_mode', 'semi_auto'),
            "file_content": getattr(h, 'file_content', ''),
            "file_path": getattr(h, 'file_path', '')
        }         for h in self.homeworks.values()]
        with open(HOMEWORK_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('homeworks', 'homework_id', data)

    def _load_submissions(self):
        if os.path.exists(SUBMISSIONS_FILE):
            try:
                with open(SUBMISSIONS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for sub_data in data:
                        self.submissions[sub_data["submission_id"]] = Submission(**sub_data)
            except:
                self._init_sample_submissions()
        else:
            self._init_sample_submissions()

    def _init_sample_submissions(self):
        today = datetime.now()
        sample_submissions = [
            {
                "submission_id": "sub001",
                "homework_id": "hw002",
                "student_id": "student1",
                "answers": [
                    {"question_id": "q1", "answer": "法拉第电磁感应定律指出，闭合电路中感应电动势的大小与穿过电路的磁通量变化率成正比。"},
                    {"question_id": "q2", "answer": "10V"},
                    {"question_id": "q3", "answer": "通过改变磁场方向观察感应电流方向"},
                    {"question_id": "q4", "answer": "B"},
                    {"question_id": "q5", "answer": "C"}
                ],
                "submission_time": (today - timedelta(days=1)).strftime("%Y-%m-%d %H:%M"),
                "status": "graded",
                "score": 92,
                "feedback": "整体表现优秀，第三题回答可以更详细一些。",
                "ai_analysis": "在电磁感应基本概念方面掌握良好，但在实验设计描述上还需加强。"
            },
            {
                "submission_id": "sub002",
                "homework_id": "hw002",
                "student_id": "student2",
                "answers": [
                    {"question_id": "q1", "answer": "不知道"},
                    {"question_id": "q2", "answer": "5V"},
                    {"question_id": "q3", "answer": "不太清楚"},
                    {"question_id": "q4", "answer": "A"},
                    {"question_id": "q5", "answer": "A"}
                ],
                "submission_time": (today - timedelta(days=2)).strftime("%Y-%m-%d %H:%M"),
                "status": "graded",
                "score": 35,
                "feedback": "需要加强电磁感应基础知识的学习。",
                "ai_analysis": "基础知识薄弱，建议复习法拉第定律和楞次定律。"
            },
            {
                "submission_id": "sub003",
                "homework_id": "hw001",
                "student_id": "student1",
                "answers": [
                    {"question_id": "q1", "answer": "B"},
                    {"question_id": "q2", "answer": "B"},
                    {"question_id": "q3", "answer": "导数表示函数在某点的变化率，几何意义是切线斜率。"},
                    {"question_id": "q4", "answer": ["A", "B"]},
                    {"question_id": "q5", "answer": "1/3"}
                ],
                "submission_time": today.strftime("%Y-%m-%d %H:%M"),
                "status": "submitted",
                "score": 0,
                "feedback": "",
                "ai_analysis": ""
            }
        ]
        for sub_data in sample_submissions:
            self.submissions[sub_data["submission_id"]] = Submission(**sub_data)
        self._save_submissions()

    def _save_submissions(self):
        data = [{
            "submission_id": s.submission_id,
            "homework_id": s.homework_id,
            "student_id": s.student_id,
            "answers": s.answers,
            "submission_time": s.submission_time,
            "status": s.status,
            "score": s.score,
            "feedback": s.feedback,
            "ai_analysis": s.ai_analysis,
            "file_path": s.file_path if hasattr(s, 'file_path') else None,
            "file_type": s.file_type if hasattr(s, 'file_type') else None,
            "content": s.content if hasattr(s, 'content') else ""
        }         for s in self.submissions.values()]
        with open(SUBMISSIONS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('submissions', 'submission_id', data)

    def _load_wrong_book(self):
        if os.path.exists(WRONG_BOOK_FILE):
            try:
                with open(WRONG_BOOK_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for item_data in data:
                        self.wrong_book[item_data["item_id"]] = WrongBookItem(**item_data)
            except:
                self._init_sample_wrong_book()
        else:
            self._init_sample_wrong_book()

    def _init_sample_wrong_book(self):
        today = datetime.now()
        sample_items = [
            {
                "item_id": "wb001",
                "student_id": "student1",
                "homework_id": "hw003",
                "question_id": "q1",
                "question_content": "This is the book ____ I bought yesterday.",
                "student_answer": "A",
                "correct_answer": "B",
                "error_type": "概念理解错误",
                "error_analysis": "对关系代词which和who的用法理解混淆，which用于指代物，who用于指代人。",
                "collection_time": (today - timedelta(days=3)).strftime("%Y-%m-%d"),
                "review_status": "reviewed"
            },
            {
                "item_id": "wb002",
                "student_id": "student1",
                "homework_id": "hw002",
                "question_id": "q2",
                "question_content": "一个匝数为100的线圈，磁通量变化率为0.1Wb/s，求感应电动势",
                "student_answer": "1V",
                "correct_answer": "10V",
                "error_type": "计算错误",
                "error_analysis": "计算时遗漏了匝数N，正确公式应为 ε = N * ΔΦ/Δt = 100 * 0.1 = 10V",
                "collection_time": (today - timedelta(days=5)).strftime("%Y-%m-%d"),
                "review_status": "pending"
            },
            {
                "item_id": "wb003",
                "student_id": "student2",
                "homework_id": "hw002",
                "question_id": "q4",
                "question_content": "感应电流的方向由什么定律确定？",
                "student_answer": "A",
                "correct_answer": "B",
                "error_type": "概念理解错误",
                "error_analysis": "安培定律描述电流与磁场的关系，而楞次定律才是确定感应电流方向的定律。",
                "collection_time": (today - timedelta(days=2)).strftime("%Y-%m-%d"),
                "review_status": "pending"
            }
        ]
        for item_data in sample_items:
            self.wrong_book[item_data["item_id"]] = WrongBookItem(**item_data)
        self._save_wrong_book()

    def _save_wrong_book(self):
        data = [{
            "item_id": w.item_id,
            "student_id": w.student_id,
            "homework_id": w.homework_id,
            "question_id": w.question_id,
            "question_content": w.question_content,
            "student_answer": w.student_answer,
            "correct_answer": w.correct_answer,
            "error_type": w.error_type,
            "error_analysis": w.error_analysis,
            "collection_time": w.collection_time,
            "review_status": w.review_status
        }         for w in self.wrong_book.values()]
        with open(WRONG_BOOK_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('wrong_book', 'item_id', data)

    def _load_knowledge_points(self):
        if os.path.exists(KNOWLEDGE_FILE):
            try:
                with open(KNOWLEDGE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for kp_data in data:
                        self.knowledge_points[kp_data["point_id"]] = KnowledgePoint(**kp_data)
            except:
                self._init_sample_knowledge()
        else:
            self._init_sample_knowledge()

    def _init_sample_knowledge(self):
        sample_knowledge = [
            {
                "point_id": "kp001",
                "name": "导数的定义与几何意义",
                "subject": "数学",
                "chapter": "第三章 导数",
                "textbook_location": "高等数学（上册）P120-135",
                "courseware_location": "微积分课件第5讲",
                "related_questions": ["q1", "q3"]
            },
            {
                "point_id": "kp002",
                "name": "定积分的计算",
                "subject": "数学",
                "chapter": "第五章 定积分",
                "textbook_location": "高等数学（上册）P200-220",
                "courseware_location": "微积分课件第8讲",
                "related_questions": ["q2", "q5"]
            },
            {
                "point_id": "kp003",
                "name": "法拉第电磁感应定律",
                "subject": "物理",
                "chapter": "第十四章 电磁感应",
                "textbook_location": "物理（选修3-2）P15-25",
                "courseware_location": "电磁感应课件第2讲",
                "related_questions": ["q1", "q2"]
            },
            {
                "point_id": "kp004",
                "name": "楞次定律",
                "subject": "物理",
                "chapter": "第十四章 电磁感应",
                "textbook_location": "物理（选修3-2）P26-35",
                "courseware_location": "电磁感应课件第3讲",
                "related_questions": ["q3", "q4", "q5"]
            },
            {
                "point_id": "kp005",
                "name": "定语从句",
                "subject": "英语",
                "chapter": "定语从句专项",
                "textbook_location": "高中英语语法大全P180-195",
                "courseware_location": "语法课件第12讲",
                "related_questions": ["q1", "q2", "q3"]
            }
        ]
        for kp_data in sample_knowledge:
            self.knowledge_points[kp_data["point_id"]] = KnowledgePoint(**kp_data)
        self._save_knowledge_points()

    def _save_knowledge_points(self):
        data = [{
            "point_id": k.point_id,
            "name": k.name,
            "subject": k.subject,
            "chapter": k.chapter,
            "textbook_location": k.textbook_location,
            "courseware_location": k.courseware_location,
            "related_questions": k.related_questions
        }         for k in self.knowledge_points.values()]
        with open(KNOWLEDGE_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('knowledge_points', 'point_id', data)

    def delete_knowledge_point(self, point_id: str) -> bool:
        if point_id in self.knowledge_points:
            del self.knowledge_points[point_id]
            self._save_knowledge_points()
            return True
        return False

    # ==================== 知识文档管理 ====================
    def _load_knowledge_docs(self):
        if os.path.exists(KNOWLEDGE_DOCS_FILE):
            try:
                with open(KNOWLEDGE_DOCS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for doc in data:
                        self.knowledge_docs[doc["doc_id"]] = KnowledgeDoc(**doc)
            except:
                pass

    def _save_knowledge_docs(self):
        data = [{
            "doc_id": d.doc_id,
            "title": d.title,
            "file_name": d.file_name,
            "file_path": d.file_path,
            "file_type": d.file_type,
            "file_size": d.file_size,
            "category": d.category,
            "course": d.course,
            "created_at": d.created_at,
            "vectorized": d.vectorized,
            "vector_status": d.vector_status
        }         for d in self.knowledge_docs.values()]
        with open(KNOWLEDGE_DOCS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('knowledge_docs', 'doc_id', data)

    def add_knowledge_doc(self, title: str, file_name: str, file_path: str,
                          file_type: str, file_size: int, category: str, course: str = "") -> str:
        import hashlib
        doc_id = hashlib.md5(f"{title}_{datetime.now().isoformat()}".encode()).hexdigest()[:12]
        doc = KnowledgeDoc(
            doc_id=doc_id, title=title, file_name=file_name,
            file_path=file_path, file_type=file_type, file_size=file_size,
            category=category, course=course
        )
        self.knowledge_docs[doc_id] = doc
        self._save_knowledge_docs()
        return doc_id

    def get_knowledge_docs(self, category: str = None) -> List[Dict]:
        result = []
        for doc in self.knowledge_docs.values():
            if category and doc.category != category:
                continue
            result.append({
                "id": doc.doc_id,
                "title": doc.title,
                "file_name": doc.file_name,
                "file_path": doc.file_path,
                "file_type": doc.file_type,
                "file_size": doc.file_size,
                "category": doc.category,
                "course": doc.course,
                "created_at": doc.created_at,
                "vectorized": doc.vectorized,
                "vector_status": doc.vector_status
            })
        return result

    def delete_knowledge_doc(self, doc_id: str) -> bool:
        if doc_id in self.knowledge_docs:
            # 同时删除磁盘上的文件
            try:
                file_path = self.knowledge_docs[doc_id].file_path
                if os.path.exists(file_path):
                    os.remove(file_path)
            except:
                pass
            del self.knowledge_docs[doc_id]
            self._save_knowledge_docs()
            return True
        return False

    def _load_collections(self):
        if os.path.exists(COLLECTIONS_FILE):
            try:
                with open(COLLECTIONS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for col_data in data:
                        self.collections[col_data["collection_id"]] = Collection(**col_data)
            except:
                self._init_sample_collections()
        else:
            self._init_sample_collections()

    def _init_sample_collections(self):
        today = datetime.now()
        sample_collections = [
            {
                "collection_id": "col001",
                "student_id": "student1",
                "point_id": "kp001",
                "knowledge_point": "导数的定义与几何意义",
                "source_homework": "高等数学：微积分第二单元测试",
                "source_score": 85,
                "master_status": "reviewing",
                "collection_time": (today - timedelta(days=4)).strftime("%Y-%m-%d"),
                "view_count": 3
            },
            {
                "collection_id": "col002",
                "student_id": "student1",
                "point_id": "kp003",
                "knowledge_point": "法拉第电磁感应定律",
                "source_homework": "物理：电磁感应实验报告",
                "source_score": 92,
                "master_status": "mastered",
                "collection_time": (today - timedelta(days=6)).strftime("%Y-%m-%d"),
                "view_count": 5
            },
            {
                "collection_id": "col003",
                "student_id": "student1",
                "point_id": "kp005",
                "knowledge_point": "定语从句",
                "source_homework": "英语：定语从句专项练习",
                "source_score": 78,
                "master_status": "reviewing",
                "collection_time": (today - timedelta(days=2)).strftime("%Y-%m-%d"),
                "view_count": 2
            }
        ]
        for col_data in sample_collections:
            self.collections[col_data["collection_id"]] = Collection(**col_data)
        self._save_collections()

    def _save_collections(self):
        data = [{
            "collection_id": c.collection_id,
            "student_id": c.student_id,
            "point_id": c.point_id,
            "knowledge_point": c.knowledge_point,
            "source_homework": c.source_homework,
            "source_score": c.source_score,
            "master_status": c.master_status,
            "collection_time": c.collection_time,
            "view_count": c.view_count
        } for c in self.collections.values()]
        with open(COLLECTIONS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('collections', 'collection_id', data)

    def _load_standards(self):
        if os.path.exists(STANDARDS_FILE):
            try:
                with open(STANDARDS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for std_data in data:
                        self.standards[std_data["standard_id"]] = StandardAnswer(**std_data)
            except:
                self._init_sample_standards()
        else:
            self._init_sample_standards()

    def _init_sample_standards(self):
        today = datetime.now()
        sample_standards = [
            {
                "standard_id": "std001",
                "homework_id": "hw002",
                "file_path": "standards/物理电磁感应标准答案.pdf",
                "file_type": "pdf",
                "upload_time": (today - timedelta(days=5)).strftime("%Y-%m-%d"),
                "scoring_rules": {
                    "q1": {"full_score": 25, "key_points": ["法拉第定律", "磁通量变化率", "比例关系"]},
                    "q2": {"full_score": 25, "formula": "ε = N * ΔΦ/Δt"},
                    "q3": {"full_score": 25, "evaluation_criteria": ["实验步骤描述清晰", "原理正确", "结论合理"]},
                    "q4": {"full_score": 12.5, "correct_option": "B"},
                    "q5": {"full_score": 12.5, "correct_option": "C"}
                }
            }
        ]
        for std_data in sample_standards:
            self.standards[std_data["standard_id"]] = StandardAnswer(**std_data)
        self._save_standards()

    def _save_standards(self):
        data = [{
            "standard_id": s.standard_id,
            "homework_id": s.homework_id,
            "file_path": s.file_path,
            "file_type": s.file_type,
            "upload_time": s.upload_time,
            "scoring_rules": s.scoring_rules
        } for s in self.standards.values()]
        with open(STANDARDS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('standards', 'standard_id', data)

    def login(self, username: str, password: str) -> Optional[Dict]:
        hashed_pwd = hashlib.md5(password.encode()).hexdigest()
        
        if MYSQL_AVAILABLE:
            try:
                connection = MySQLConnection().get_connection()
                if connection:
                    cursor = connection.cursor(dictionary=True)
                    query = "SELECT user_id, username, role, class_name FROM users WHERE username = %s AND password = %s"
                    cursor.execute(query, (username, hashed_pwd))
                    user = cursor.fetchone()
                    cursor.close()
                    
                    if user:
                        token = jwt.encode({
                            "user_id": user["user_id"],
                            "username": user["username"],
                            "role": user["role"],
                            "class_name": user.get("class_name", ""),
                            "exp": datetime.now() + timedelta(hours=24)
                        }, SECRET_KEY, algorithm=ALGORITHM)
                        return {
                            "success": True,
                            "token": token,
                            "user_id": user["user_id"],
                            "username": user["username"],
                            "role": user["role"],
                            "class_name": user.get("class_name", "")
                        }
            except Error as e:
                print(f"MySQL登录查询失败: {e}")
        
        for user in self.users.values():
            if user.username == username and user.password == hashed_pwd:
                token = jwt.encode({
                    "user_id": user.user_id,
                    "username": user.username,
                    "role": user.role,
                    "class_name": user.class_name,
                    "exp": datetime.now() + timedelta(hours=24)
                }, SECRET_KEY, algorithm=ALGORITHM)
                return {
                    "success": True,
                    "token": token,
                    "user_id": user.user_id,
                    "username": user.username,
                    "role": user.role,
                    "class_name": user.class_name
                }
        return None

    def verify_token(self, token: str) -> Optional[Dict]:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            return payload
        except:
            return None

    def add_record(self, subject: str, title: str, score: int, max_score: int):
        task_id = str(len(self.records) + 1)
        date = datetime.now().strftime("%Y-%m-%d")
        record = GradingRecord(task_id, subject, title, score, max_score, date)
        self.records.insert(0, record)
        self._save_records()
        return record

    def get_month_count(self) -> int:
        today = datetime.now()
        month_start = today.replace(day=1)
        count = 0
        for r in self.records:
            try:
                record_date = datetime.strptime(r.date, "%Y-%m-%d")
                if record_date >= month_start:
                    count += 1
            except:
                pass
        return count

    def get_avg_accuracy(self) -> float:
        if not self.records:
            return 0.0
        total_accuracy = sum(r.accuracy for r in self.records)
        return round(total_accuracy / len(self.records), 1)

    def get_recent_records(self, limit: int = 5) -> List[Dict]:
        recent = self.records[:limit]
        return [{
            "task_id": r.task_id,
            "subject": r.subject,
            "title": r.title,
            "score": r.score,
            "date": r.date
        } for r in recent]

    def get_latest_record(self) -> Optional[Dict]:
        if self.records:
            r = self.records[0]
            return {
                "task_id": r.task_id,
                "subject": r.subject,
                "title": r.title,
                "score": r.score,
                "max_score": r.max_score,
                "accuracy": r.accuracy,
                "date": r.date
            }
        return None

    def get_subject_stats(self) -> Dict[str, Dict]:
        stats = {}
        for r in self.records:
            if r.subject not in stats:
                stats[r.subject] = {"count": 0, "total_score": 0, "total_max": 0}
            stats[r.subject]["count"] += 1
            stats[r.subject]["total_score"] += r.score
            stats[r.subject]["total_max"] += r.max_score
        
        result = {}
        for subject, data in stats.items():
            avg_accuracy = (data["total_score"] / data["total_max"]) * 100 if data["total_max"] > 0 else 0
            result[subject] = {
                "count": data["count"],
                "avg_accuracy": round(avg_accuracy, 1)
            }
        return result

    def get_error_distribution(self) -> Dict[str, int]:
        return {
            "概念混淆": 35,
            "计算失误": 25,
            "逻辑断层": 15,
            "审题不清": 15,
            "正确无误": 10
        }

    def get_radar_data(self) -> Dict:
        return {
            "dimensions": ["计算精度", "知识记忆", "逻辑链条", "公式应用", "实验设计"],
            "values": [85, 72, 88, 90, 78]
        }

    def get_all_homeworks(self, teacher_id: str = None) -> List[Dict]:
        result = []
        for hw in self.homeworks.values():
            if teacher_id and hw.created_by != teacher_id:
                continue
            submissions = self.get_submissions_by_homework(hw.homework_id)
            # 通过 class_id 反查班级名（若 class_id 本身就是班级名则直接用）
            class_name = getattr(hw, 'class_id', None) or ''
            # 尝试从 users 中查找是否有教师关联此班级名
            for u in self.users.values():
                if u.class_name == class_name:
                    break
            else:
                # class_id 不是班级名，检查是否有 class_ 前缀需要处理
                if class_name.startswith('class_'):
                    # 尝试匹配 users 中的班级
                    pass
            result.append({
                "homework_id": hw.homework_id,
                "title": hw.title,
                "subject": hw.subject,
                "description": hw.description,
                "max_score": hw.max_score,
                "deadline": hw.deadline,
                "status": hw.status,
                "created_by": getattr(hw, 'created_by', ''),
                "created_at": hw.created_at,
                "question_count": len(hw.questions),
                "course_id": hw.course_id,
                "chapter_id": hw.chapter_id,
                "section_id": hw.section_id,
                "class_id": getattr(hw, 'class_id', None),
                "class_name": class_name,
                "ai_mode": getattr(hw, 'ai_mode', 'semi_auto'),
                "submission_count": len(submissions),
                "file_content": getattr(hw, 'file_content', ''),
                "file_path": getattr(hw, 'file_path', '')
            })
        return sorted(result, key=lambda x: x["created_at"], reverse=True)

    def get_homework_detail(self, homework_id: str) -> Optional[Dict]:
        hw = self.homeworks.get(homework_id)
        if not hw:
            return None
        return {
            "homework_id": hw.homework_id,
            "title": hw.title,
            "subject": hw.subject,
            "description": hw.description,
            "questions": hw.questions,
            "max_score": hw.max_score,
            "deadline": hw.deadline,
            "status": hw.status,
            "created_by": hw.created_by,
            "created_at": hw.created_at,
            "course_id": hw.course_id,
            "chapter_id": hw.chapter_id,
            "section_id": hw.section_id,
            "class_id": hw.class_id,
            "ai_mode": getattr(hw, 'ai_mode', 'semi_auto'),
            "file_content": getattr(hw, 'file_content', ''),
            "file_path": getattr(hw, 'file_path', '')
        }

    def add_homework(self, title: str, subject: str, description: str, questions: List[Dict], 
                     max_score: int, deadline: str, created_by: str, 
                     course_id: str = None, chapter_id: str = None, section_id: str = None,
                     class_id: str = None, ai_mode: str = "semi_auto",
                     file_content: str = "", file_path: str = "") -> Homework:
        homework_id = f"hw{str(len(self.homeworks) + 1).zfill(3)}"
        hw = Homework(
            homework_id=homework_id,
            title=title,
            subject=subject,
            description=description,
            questions=questions,
            max_score=max_score,
            deadline=deadline,
            status="active",
            created_by=created_by,
            created_at=datetime.now().strftime("%Y-%m-%d"),
            course_id=course_id,
            chapter_id=chapter_id,
            section_id=section_id,
            class_id=class_id,
            ai_mode=ai_mode,
            file_content=file_content,
            file_path=file_path
        )
        self.homeworks[homework_id] = hw
        self._save_homeworks()
        return hw

    def update_homework(self, homework_id: str, **kwargs) -> bool:
        hw = self.homeworks.get(homework_id)
        if not hw:
            return False
        for key, value in kwargs.items():
            if hasattr(hw, key):
                setattr(hw, key, value)
        self._save_homeworks()
        return True

    def delete_homework(self, homework_id: str) -> bool:
        if homework_id in self.homeworks:
            del self.homeworks[homework_id]
            self._save_homeworks()
            return True
        return False

    def get_submissions_by_homework(self, homework_id: str) -> List[Dict]:
        result = []
        for sub in self.submissions.values():
            if sub.homework_id == homework_id:
                user = self.users.get(sub.student_id)
                hw = self.homeworks.get(sub.homework_id)
                result.append({
                    "submission_id": sub.submission_id,
                    "student_id": sub.student_id,
                    "student_name": user.username if user else "",
                    "class_name": user.class_name if user and hasattr(user, 'class_name') else "",
                    "submission_time": sub.submission_time,
                    "status": sub.status,
                    "score": sub.score,
                    "answers": sub.answers,
                    "feedback": sub.feedback,
                    "ai_analysis": sub.ai_analysis,
                    "homework_title": hw.title if hw else "",
                    "questions": hw.questions if hw else [],
                    "max_score": hw.max_score if hw else 100,
                    "file_path": sub.file_path if hasattr(sub, 'file_path') else None,
                    "file_type": sub.file_type if hasattr(sub, 'file_type') else None,
                    "content": sub.content if hasattr(sub, 'content') else ""
                })
        return sorted(result, key=lambda x: x["submission_time"], reverse=True)

    def get_submission_detail(self, submission_id: str) -> Optional[Dict]:
        sub = self.submissions.get(submission_id)
        if not sub:
            return None
        hw = self.homeworks.get(sub.homework_id)
        user = self.users.get(sub.student_id)
        return {
            "submission_id": sub.submission_id,
            "homework_id": sub.homework_id,
            "homework_title": hw.title if hw else "",
            "student_id": sub.student_id,
            "student_name": user.username if user else "",
            "answers": sub.answers,
            "submission_time": sub.submission_time,
            "status": sub.status,
            "score": sub.score,
            "max_score": hw.max_score if hw else 100,
            "feedback": sub.feedback,
            "ai_analysis": sub.ai_analysis,
            "file_path": sub.file_path if hasattr(sub, 'file_path') else None,
            "file_type": sub.file_type if hasattr(sub, 'file_type') else None,
            "content": sub.content if hasattr(sub, 'content') else ""
        }

    def update_submission_content(self, submission_id: str, content: str) -> bool:
        """更新提交的 OCR 解析文本内容"""
        sub = self.submissions.get(submission_id)
        if not sub:
            return False
        sub.content = content
        self._save_submissions()
        return True

    def add_submission(self, homework_id: str, student_id: str, answers: List[Dict],
                        file_path: str = None, file_type: str = None) -> Submission:
        submission_id = f"sub{str(len(self.submissions) + 1).zfill(3)}"
        sub = Submission(
            submission_id=submission_id,
            homework_id=homework_id,
            student_id=student_id,
            answers=answers,
            submission_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
            status="submitted",
            score=0,
            feedback="",
            ai_analysis="",
            file_path=file_path,
            file_type=file_type
        )
        self.submissions[submission_id] = sub
        self._save_submissions()
        return sub

    def grade_submission(self, submission_id: str, score: int, feedback: str, ai_analysis: str) -> bool:
        sub = self.submissions.get(submission_id)
        if not sub:
            return False
        sub.score = score
        sub.feedback = feedback
        sub.ai_analysis = ai_analysis
        sub.status = "graded"
        self._save_submissions()
        return True

    def get_student_submissions(self, student_id: str) -> List[Dict]:
        result = []
        for sub in self.submissions.values():
            if sub.student_id == student_id:
                hw = self.homeworks.get(sub.homework_id)
                result.append({
                    "submission_id": sub.submission_id,
                    "homework_id": sub.homework_id,
                    "title": hw.title if hw else "",
                    "homework_title": hw.title if hw else "",
                    "subject": hw.subject if hw else "",
                    "submission_time": sub.submission_time,
                    "graded_time": sub.submission_time if sub.status == "graded" else "",
                    "status": sub.status,
                    "score": sub.score,
                    "max_score": hw.max_score if hw else 100
                })
        return sorted(result, key=lambda x: x["submission_time"], reverse=True)

    def get_wrong_book_items(self, student_id: str) -> List[Dict]:
        result = []
        for item in self.wrong_book.values():
            if item.student_id == student_id:
                result.append({
                    "item_id": item.item_id,
                    "homework_id": item.homework_id,
                    "question_id": item.question_id,
                    "question_content": item.question_content,
                    "student_answer": item.student_answer,
                    "correct_answer": item.correct_answer,
                    "error_type": item.error_type,
                    "error_analysis": item.error_analysis,
                    "collection_time": item.collection_time,
                    "review_status": item.review_status
                })
        return sorted(result, key=lambda x: x["collection_time"], reverse=True)

    def add_wrong_book_item(self, student_id: str, homework_id: str, question_id: str, 
                           question_content: str, student_answer: str, correct_answer: str,
                           error_type: str, error_analysis: str) -> WrongBookItem:
        item_id = f"wb{str(len(self.wrong_book) + 1).zfill(3)}"
        item = WrongBookItem(
            item_id=item_id,
            student_id=student_id,
            homework_id=homework_id,
            question_id=question_id,
            question_content=question_content,
            student_answer=student_answer,
            correct_answer=correct_answer,
            error_type=error_type,
            error_analysis=error_analysis,
            collection_time=datetime.now().strftime("%Y-%m-%d"),
            review_status="pending"
        )
        self.wrong_book[item_id] = item
        self._save_wrong_book()
        return item

    def update_wrong_book_status(self, item_id: str, status: str) -> bool:
        item = self.wrong_book.get(item_id)
        if not item:
            return False
        item.review_status = status
        self._save_wrong_book()
        return True

    def mark_wrong_resolved(self, item_id: str) -> bool:
        """
        标记错题已掌握（review_status -> 'resolved'）
        兼容前端 /api/student/wrong-questions/{id}/resolve POST
        """
        return self.update_wrong_book_status(item_id, "resolved")

    def remove_wrong_item(self, item_id: str) -> bool:
        """
        删除错题本条目
        兼容前端 /api/student/wrong-questions/{id} DELETE
        """
        if item_id in self.wrong_book:
            del self.wrong_book[item_id]
            self._save_wrong_book()
            return True
        return False

    def remove_collection(self, collection_id: str) -> bool:
        """
        删除收藏（已在 delete_collection 同义实现，保留别名以兼容前端）
        兼容前端 /api/student/knowledge-favorites/{id} DELETE
        """
        return self.delete_collection(collection_id)

    def get_knowledge_points(self, subject: str = None) -> List[Dict]:
        result = []
        for kp in self.knowledge_points.values():
            if subject and kp.subject != subject:
                continue
            result.append({
                "point_id": kp.point_id,
                "name": kp.name,
                "subject": kp.subject,
                "chapter": kp.chapter,
                "textbook_location": kp.textbook_location,
                "courseware_location": kp.courseware_location,
                "related_questions_count": len(kp.related_questions)
            })
        return sorted(result, key=lambda x: x["subject"])

    def get_knowledge_point_detail(self, point_id: str) -> Optional[Dict]:
        kp = self.knowledge_points.get(point_id)
        if not kp:
            return None
        return {
            "point_id": kp.point_id,
            "name": kp.name,
            "subject": kp.subject,
            "chapter": kp.chapter,
            "textbook_location": kp.textbook_location,
            "courseware_location": kp.courseware_location,
            "related_questions": kp.related_questions
        }

    def get_collections(self, student_id: str) -> List[Dict]:
        result = []
        for col in self.collections.values():
            if col.student_id == student_id:
                kp = self.knowledge_points.get(col.point_id)
                result.append({
                    "collection_id": col.collection_id,
                    "point_id": col.point_id,
                    "knowledge_point": col.knowledge_point,
                    "subject": kp.subject if kp else "",
                    "chapter": kp.chapter if kp else "",
                    "source_homework": col.source_homework,
                    "source_score": col.source_score,
                    "master_status": col.master_status,
                    "collection_time": col.collection_time,
                    "view_count": col.view_count
                })
        return sorted(result, key=lambda x: x["collection_time"], reverse=True)

    def add_collection(self, student_id: str, point_id: str, knowledge_point: str,
                      source_homework: str, source_score: int) -> Collection:
        collection_id = f"col{str(len(self.collections) + 1).zfill(3)}"
        col = Collection(
            collection_id=collection_id,
            student_id=student_id,
            point_id=point_id,
            knowledge_point=knowledge_point,
            source_homework=source_homework,
            source_score=source_score,
            master_status="reviewing",
            collection_time=datetime.now().strftime("%Y-%m-%d"),
            view_count=0
        )
        self.collections[collection_id] = col
        self._save_collections()
        return col

    def update_collection_status(self, collection_id: str, status: str) -> bool:
        col = self.collections.get(collection_id)
        if not col:
            return False
        col.master_status = status
        self._save_collections()
        return True

    def increment_collection_view(self, collection_id: str) -> bool:
        col = self.collections.get(collection_id)
        if not col:
            return False
        col.view_count += 1
        self._save_collections()
        return True

    def delete_collection(self, collection_id: str) -> bool:
        if collection_id in self.collections:
            del self.collections[collection_id]
            self._save_collections()
            return True
        return False

    def get_standard_answer(self, homework_id: str) -> Optional[Dict]:
        for std in self.standards.values():
            if std.homework_id == homework_id:
                return {
                    "standard_id": std.standard_id,
                    "homework_id": std.homework_id,
                    "file_path": std.file_path,
                    "file_type": std.file_type,
                    "upload_time": std.upload_time,
                    "scoring_rules": std.scoring_rules
                }
        return None

    def add_standard_answer(self, homework_id: str, file_path: str, file_type: str, 
                           scoring_rules: Dict = {}) -> StandardAnswer:
        standard_id = f"std{str(len(self.standards) + 1).zfill(3)}"
        std = StandardAnswer(
            standard_id=standard_id,
            homework_id=homework_id,
            file_path=file_path,
            file_type=file_type,
            upload_time=datetime.now().strftime("%Y-%m-%d"),
            scoring_rules=scoring_rules
        )
        self.standards[standard_id] = std
        self._save_standards()
        return std

    def get_teacher_dashboard_data(self, teacher_id: str) -> Dict:
        homeworks = self.get_all_homeworks(teacher_id)
        active_count = sum(1 for hw in homeworks if hw["status"] == "active")
        
        submissions_count = 0
        graded_count = 0
        total_score = 0
        score_count = 0
        
        for hw in homeworks:
            subs = self.get_submissions_by_homework(hw["homework_id"])
            submissions_count += len(subs)
            graded_count += sum(1 for sub in subs if sub["status"] == "graded")
            for sub in subs:
                if sub["score"] > 0:
                    total_score += sub["score"]
                    score_count += 1
        
        avg_score = round(total_score / score_count, 1) if score_count > 0 else 0
        
        recent_submissions = []
        all_submissions = []
        for hw in homeworks:
            subs = self.get_submissions_by_homework(hw["homework_id"])
            all_submissions.extend([{**sub, "homework_title": hw["title"], "subject": hw["subject"]} for sub in subs])
        
        all_submissions.sort(key=lambda x: x["submission_time"], reverse=True)
        recent_submissions = all_submissions[:5]
        
        error_dist = self.get_error_distribution()
        
        subject_stats = {}
        for hw in homeworks:
            subject = hw["subject"]
            if subject not in subject_stats:
                subject_stats[subject] = {"homework_count": 0, "submission_count": 0}
            subject_stats[subject]["homework_count"] += 1
            subject_stats[subject]["submission_count"] += len(self.get_submissions_by_homework(hw["homework_id"]))
        
        return {
            "pending_count": submissions_count - graded_count,
            "graded_count": graded_count,
            "homework_count": len(homeworks),
            "avg_score": avg_score,
            "recent_submissions": recent_submissions,
            "error_distribution": error_dist,
            "subject_stats": subject_stats,
            "ai_efficiency": round((graded_count / submissions_count) * 100, 1) if submissions_count > 0 else 0
        }

    def get_student_dashboard_data(self, student_id: str) -> Dict:
        submissions = self.get_student_submissions(student_id)
        
        pending_count = sum(1 for sub in submissions if sub["status"] not in ["submitted", "graded"])
        submitted_count = sum(1 for sub in submissions if sub["status"] == "submitted")
        graded_count = sum(1 for sub in submissions if sub["status"] == "graded")
        
        total_score = sum(sub["score"] for sub in submissions if sub["status"] == "graded")
        total_max = sum(sub["max_score"] for sub in submissions if sub["status"] == "graded")
        avg_score = round(total_score / graded_count, 1) if graded_count > 0 else 0
        
        recent_submissions = submissions[:5]
        
        wrong_items = self.get_wrong_book_items(student_id)
        wrong_count = len(wrong_items)
        reviewed_count = sum(1 for item in wrong_items if item["review_status"] == "reviewed")
        mastery_rate = round((reviewed_count / wrong_count) * 100, 1) if wrong_count > 0 else 0
        
        collections = self.get_collections(student_id)
        collection_count = len(collections)
        
        return {
            "pending_count": pending_count,
            "submitted_count": submitted_count,
            "graded_count": graded_count,
            "avg_score": avg_score,
            "recent_submissions": recent_submissions,
            "wrong_count": wrong_count,
            "mastery_rate": mastery_rate,
            "collection_count": collection_count
        }

    def get_polling_counts_teacher(self, teacher_id: str) -> Dict:
        """轻量轮询计数 — 教师端（高频调用，不做重计算）"""
        homeworks = self.get_all_homeworks(teacher_id)
        submissions_count = 0
        graded_count = 0
        for hw in homeworks:
            subs = self.get_submissions_by_homework(hw["homework_id"])
            submissions_count += len(subs)
            graded_count += sum(1 for sub in subs if sub["status"] == "graded")
        return {
            "pending_count": submissions_count - graded_count,
            "total_submissions": submissions_count,
            "graded_count": graded_count,
            "homework_count": len(homeworks),
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    def get_polling_counts_student(self, student_id: str) -> Dict:
        """轻量轮询计数 — 学生端（高频调用，不做重计算）"""
        submissions = self.get_student_submissions(student_id)
        pending_count = sum(1 for sub in submissions if sub["status"] not in ["submitted", "graded"])
        submitted_count = sum(1 for sub in submissions if sub["status"] == "submitted")
        graded_count = sum(1 for sub in submissions if sub["status"] == "graded")

        # 新作业：活跃作业中 - 已提交的作业数（需按班级过滤）
        student = self.users.get(student_id)
        student_class = student.class_name if student else ""
        all_homeworks = self.get_all_homeworks()
        
        # 按班级过滤作业
        if student_class:
            filtered_homeworks = []
            for hw in all_homeworks:
                hw_class_id = hw.get("class_id", "")
                if not hw_class_id or hw_class_id == student_class:
                    created_by = hw.get("created_by", "")
                    teacher = self.users.get(created_by) if isinstance(created_by, str) else None
                    if not teacher or teacher.class_name == student_class or not hw_class_id:
                        filtered_homeworks.append(hw)
        else:
            filtered_homeworks = all_homeworks

        active_homeworks = [hw for hw in filtered_homeworks if hw.get("status") == "active"]
        submitted_hw_ids = set(sub.get("homework_id", "") for sub in submissions if sub.get("status") in ["submitted", "graded"])
        new_homework_count = sum(1 for hw in active_homeworks if hw["homework_id"] not in submitted_hw_ids)

        # 最新批改结果
        latest_graded = None
        for sub in sorted(submissions, key=lambda s: s.get("graded_time", ""), reverse=True):
            if sub.get("status") == "graded" and sub.get("score", 0) > 0:
                latest_graded = {
                    "submission_id": sub.get("submission_id", ""),
                    "homework_title": sub.get("homework_title", ""),
                    "score": sub.get("score", 0),
                    "max_score": sub.get("max_score", 0),
                    "graded_time": sub.get("graded_time", "")
                }
                break

        return {
            "pending_count": pending_count,
            "submitted_count": submitted_count,
            "graded_count": graded_count,
            "new_homework_count": new_homework_count,
            "latest_graded": latest_graded,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    def get_grade_analysis(self) -> Dict:
        scores = [r.score for r in self.records]
        if not scores:
            return {
                "distribution": [0, 0, 0, 0, 0],
                "avg_score": 0,
                "median": 0,
                "std_dev": 0,
                "pass_rate": 0,
                "pass_count": 0,
                "total_count": 0
            }
        
        total_count = len(scores)
        avg_score = round(sum(scores) / total_count, 1)
        sorted_scores = sorted(scores)
        median = sorted_scores[total_count // 2] if total_count > 0 else 0
        
        variance = sum((s - avg_score) ** 2 for s in scores) / total_count
        std_dev = round(variance ** 0.5, 1)
        
        pass_count = sum(1 for s in scores if s >= 60)
        pass_rate = round((pass_count / total_count) * 100, 1)
        
        distribution = [0, 0, 0, 0, 0]
        for s in scores:
            if s < 60:
                distribution[0] += 1
            elif s < 70:
                distribution[1] += 1
            elif s < 80:
                distribution[2] += 1
            elif s < 90:
                distribution[3] += 1
            else:
                distribution[4] += 1
        
        return {
            "distribution": distribution,
            "avg_score": avg_score,
            "median": median,
            "std_dev": std_dev,
            "pass_rate": pass_rate,
            "pass_count": pass_count,
            "total_count": total_count,
            "ranking": sorted([{"task_id": r.task_id, "subject": r.subject, "title": r.title, "score": r.score} 
                            for r in self.records], key=lambda x: x["score"], reverse=True)
        }

    def get_knowledge_mastery(self) -> Dict:
        return {
            "dimensions": ["管理学基础", "决策理论", "组织行为学", "战略管理", "人力资源管理", "市场营销", "运营管理", "财务管理"],
            "values": [85, 76, 82, 65, 78, 88, 72, 70]
        }

    def get_error_analysis(self) -> Dict:
        return {
            "concept_errors": 35,
            "calculation_errors": 25,
            "comprehension_errors": 20,
            "implementation_errors": 15,
            "other_errors": 5,
            "question_errors": [
                {"question_id": "q1", "error_rate": 15, "main_reason": "概念理解"},
                {"question_id": "q2", "error_rate": 25, "main_reason": "计算错误"},
                {"question_id": "q3", "error_rate": 30, "main_reason": "审题不清"},
                {"question_id": "q4", "error_rate": 20, "main_reason": "概念理解"},
                {"question_id": "q5", "error_rate": 10, "main_reason": "计算错误"}
            ],
            "suggestion": "建议加强战略管理和运营管理的理论学习，特别是波特五力模型和精益生产等核心概念。"
        }

    def _load_courses(self):
        if os.path.exists(COURSES_FILE):
            try:
                with open(COURSES_FILE, 'r', encoding='utf-8') as f:
                    self.courses = json.load(f)
            except:
                self._init_sample_courses()
        else:
            self._init_sample_courses()

    def _init_sample_courses(self):
        self.courses = [
            {
                "course_id": "course001",
                "course_name": "高等数学",
                "course_code": "MATH101",
                "teacher_id": "teacher1",
                "subject": "math",
                "chapters": [
                    {
                        "chapter_id": "ch001",
                        "chapter_name": "第一章：函数与极限",
                        "chapter_code": "1.1",
                        "sections": []
                    }
                ]
            }
        ]
        self._save_courses()

    def _save_courses(self):
        with open(COURSES_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.courses, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('courses', 'course_id', self.courses)

    def get_courses(self, teacher_id: str = None) -> List[Dict]:
        if teacher_id:
            return [c for c in self.courses if c.get("teacher_id") == teacher_id]
        return self.courses

    # ==================== 用户设置/偏好管理 (D-15, D-16) ====================
    def _load_settings(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for item in data:
                        uid = item.get("user_id", "")
                        if uid:
                            self.user_settings[uid] = UserSettings(uid, item)
            except:
                pass

    def _save_settings(self):
        data = [s.to_dict() for s in self.user_settings.values()]
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if self.use_mysql:
            self._mysql_save('user_settings', 'user_id', data)

    def get_user_settings(self, user_id: str) -> Dict:
        """获取用户设置，如不存在则返回默认值"""
        if user_id not in self.user_settings:
            # 初始化默认设置
            user = self.users.get(user_id)
            username = user.username if user else ""
            class_name = user.class_name if user and hasattr(user, 'class_name') else ""
            self.user_settings[user_id] = UserSettings(user_id, {
                "real_name": username,
                "email": "",
                "phone": "",
                "auto_grade": True,
                "low_confidence_flag": True,
                "auto_notify_student": True,
                "confidence_threshold": 75,
                "notify_homework_submit": True,
                "notify_grade_done": True,
                "notify_deadline": True,
                "notify_system": False,
                "notify_grade_result": True,
                "notify_deadline_remind": True,
                "notify_wrongbook_review": True,
                "notify_new_courseware": False,
                "default_difficulty": 3,
                "questions_per_practice": 5,
                "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            self._save_settings()
        return self.user_settings[user_id].to_dict()

    def update_user_settings(self, user_id: str, updates: Dict) -> Dict:
        """更新用户设置，只更新提供的字段"""
        current = self.get_user_settings(user_id)
        current.update(updates)
        current["user_id"] = user_id
        current["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.user_settings[user_id] = UserSettings(user_id, current)
        self._save_settings()
        return self.user_settings[user_id].to_dict()

    def register(self, username: str, password: str, real_name: str = "",
                  role: str = "student", class_name: str = "") -> Dict:
        """新用户注册"""
        import hashlib as hl
        user_id = f"{role}{str(len(self.users) + 1)}"
        # 防止ID冲突
        while user_id in self.users:
            user_id = f"{role}{str(len(self.users) + int(user_id[-1]) + 1)}"
        hashed_pwd = hl.md5(password.encode()).hexdigest()
        user = User(user_id, username, hashed_pwd, role, class_name)
        self.users[user_id] = user
        self._save_users()
        # 为新用户创建设置
        token = jwt.encode({
            "user_id": user_id,
            "username": username,
            "role": role,
            "class_name": class_name,
            "exp": datetime.now() + timedelta(hours=24)
        }, SECRET_KEY, algorithm=ALGORITHM)
        return {
            "success": True,
            "token": token,
            "user_id": user_id,
            "username": username,
            "role": role,
            "class_name": class_name
        }

data_store = DataStore()