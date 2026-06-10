from fastapi import FastAPI, HTTPException, Depends, Request, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import os
import mimetypes
import logging
import time
import json
from datetime import datetime
from typing import Optional, List, Dict

# 项目路径工具（绝对路径）
from utils.paths import (
    PROJECT_ROOT, STATIC_DIR, DATA_DIR, SERVER_OUT_LOG, SERVER_ERR_LOG,
    abs_path, ensure_dir
)

from routes.grading import router as grading_router
from routes.agent import router as agent_router
from routes.health import router as health_router
from routes.file_parser import router as file_parser_router
from routes.student_list import router as student_list_router
from utils.data_store import data_store
from utils.task_queue import task_queue

# 新增 Agent 导入
from agents.vectorization_agent import VectorizationAgent
from agents.question_generation_agent import QuestionGenerationAgent
from agents.ocr_agent import OCRAgent
from agents.tutor_agent import TutorAgent
from agents.auto_grading_agent import AutoGradingAgent
from agents.plagiarism_agent import PlagiarismAgent
from agents.student_profile_agent import StudentProfileAgent
from agents.difficulty_agent import DifficultyAgent
from agents.early_warning_agent import EarlyWarningAgent
from agents.retry_agent import RetryAgent
from agents.retrieval_agent import RetrievalAgent
from utils.rag_utils import RAGRetriever

# 初始化 RAG 检索器（单例，必须在其他 Agent 之前初始化）
rag_retriever = RAGRetriever()      # 直接 RAG 检索器（前端 API 使用）

# 初始化新 Agent 实例（单例模式内聚）
vectorization_agent = VectorizationAgent(rag_retriever=rag_retriever)
question_gen_agent = QuestionGenerationAgent(rag_retriever=rag_retriever)
tutor_agent = TutorAgent(rag_retriever=rag_retriever)
auto_grading_agent = AutoGradingAgent()
plagiarism_agent = PlagiarismAgent()
profile_agent = StudentProfileAgent()
difficulty_agent = DifficultyAgent()
early_warning_agent = EarlyWarningAgent()
retry_agent = RetryAgent()
retrieval_agent = RetrievalAgent(rag_retriever=rag_retriever)  # RAG 知识检索
ocr_agent = OCRAgent()              # OCR 文本识别（PaddleOCR-VL）

load_dotenv()

app = FastAPI(
    title="花卷智批系统",
    description="基于 RAG 与 LangGraph 的智能作业批改系统",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 结构化日志系统 (D-9) ====================
# 配置日志格式：时间 | 级别 | 模块 | 消息
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(name)-20s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(str(SERVER_OUT_LOG), encoding='utf-8'),
        logging.FileHandler(str(SERVER_ERR_LOG), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
# 错误日志单独处理
error_handler = logging.FileHandler(str(SERVER_ERR_LOG), encoding='utf-8')
error_handler.setLevel(logging.WARNING)
error_handler.setFormatter(logging.Formatter(
    '%(asctime)s | %(levelname)-7s | %(name)-20s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
))
logging.getLogger().addHandler(error_handler)

logger = logging.getLogger('main')

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """请求追踪中间件：记录每个请求的方法、路径、耗时和状态码"""
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    logger.info(f"{request.method:6s} {request.url.path:50s} → {response.status_code} ({duration:.3f}s)")
    if response.status_code >= 400:
        logger.warning(f"  ⚠ {request.method} {request.url.path} returned {response.status_code}")
    return response

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(grading_router, prefix="/api/grading", tags=["作业批改"])
app.include_router(agent_router, prefix="/api/agent", tags=["AI 代理"])
app.include_router(health_router, prefix="/api/health", tags=["健康检查"])
app.include_router(file_parser_router, tags=["文件解析"])
app.include_router(student_list_router, tags=["学生数据"])

class LoginRequest(BaseModel):
    username: str
    password: str

class SettingsUpdateRequest(BaseModel):
    real_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    auto_grade: Optional[bool] = None
    low_confidence_flag: Optional[bool] = None
    auto_notify_student: Optional[bool] = None
    confidence_threshold: Optional[int] = None
    notify_homework_submit: Optional[bool] = None
    notify_grade_done: Optional[bool] = None
    notify_deadline: Optional[bool] = None
    notify_system: Optional[bool] = None
    notify_grade_result: Optional[bool] = None
    notify_deadline_remind: Optional[bool] = None
    notify_wrongbook_review: Optional[bool] = None
    notify_new_courseware: Optional[bool] = None
    default_difficulty: Optional[int] = None
    questions_per_practice: Optional[int] = None

@app.get("/api/studentlist", tags=["作业管理"])
async def get_student_list():
    """读取studentlist.txt获取班级和学生信息"""
    try:
        student_list_path = abs_path("studentlist.txt")
        if not os.path.exists(student_list_path):
            return {"success": False, "message": "学生列表文件不存在", "data": {"classes": [], "students": []}}

        with open(student_list_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        if len(lines) < 1:
            return {"success": True, "data": {"classes": [], "students": []}}

        classes = set()
        students_by_class = {}

        for line in lines:
            parts = line.strip().split(',')
            if len(parts) >= 2:
                class_name = parts[0].strip()
                student_name = parts[1].strip()
                if class_name and student_name:
                    classes.add(class_name)
                    if class_name not in students_by_class:
                        students_by_class[class_name] = []
                    if student_name not in students_by_class[class_name]:
                        students_by_class[class_name].append(student_name)

        class_list = sorted(list(classes))

        return {
            "success": True,
            "data": {
                "classes": class_list,
                "students_by_class": students_by_class
            }
        }
    except Exception as e:
        return {"success": False, "message": str(e), "data": {"classes": [], "students": []}}

class CreateHomeworkRequest(BaseModel):
    title: str
    subject: str
    description: str
    questions: List[Dict]
    max_score: int
    deadline: str
    created_by: str
    course_id: Optional[str] = None
    chapter_id: Optional[str] = None
    section_id: Optional[str] = None
    class_id: Optional[str] = None
    ai_mode: Optional[str] = "semi_auto"
    file_content: Optional[str] = ""
    file_path: Optional[str] = ""

class SubmitHomeworkRequest(BaseModel):
    homework_id: str
    student_id: str
    answers: List[Dict]

class GradeRequest(BaseModel):
    submission_id: str
    score: int
    feedback: str
    ai_analysis: str
    auto_grade: bool = False  # True=触发 LangGraph AI 自动批改；False=手动批改（兼容旧前端）

def get_current_user(request: Request):
    token = request.query_params.get("token")
    
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
    
    if not token:
        return {"role": "student", "user_id": "guest", "username": "guest", "class_name": ""}

    user_data = data_store.verify_token(token)
    if user_data is None:
        return {"role": "student", "user_id": "guest", "username": "guest", "class_name": ""}
    
    # 补充 class_name（兼容旧 token）
    if "class_name" not in user_data or not user_data["class_name"]:
        user_obj = data_store.users.get(user_data.get("user_id", ""))
        if user_obj:
            user_data["class_name"] = user_obj.class_name
        else:
            user_data["class_name"] = user_data.get("class_name", "")
    
    return user_data

@app.post("/api/login", tags=["用户认证"])
async def login(request: LoginRequest):
    result = data_store.login(request.username, request.password)
    if result:
        # 附加用户设置
        try:
            settings = data_store.get_user_settings(result.get("user_id", ""))
            result["settings"] = {
                "real_name": settings.get("real_name", result.get("username", "")),
                "email": settings.get("email", ""),
                "phone": settings.get("phone", ""),
                "auto_grade": settings.get("auto_grade", True),
                "low_confidence_flag": settings.get("low_confidence_flag", True),
                "auto_notify_student": settings.get("auto_notify_student", True),
                "confidence_threshold": settings.get("confidence_threshold", 75),
                "notify_homework_submit": settings.get("notify_homework_submit", True),
                "notify_grade_done": settings.get("notify_grade_done", True),
                "notify_deadline": settings.get("notify_deadline", True),
                "notify_system": settings.get("notify_system", False),
                "notify_grade_result": settings.get("notify_grade_result", True),
                "notify_deadline_remind": settings.get("notify_deadline_remind", True),
                "notify_wrongbook_review": settings.get("notify_wrongbook_review", True),
                "notify_new_courseware": settings.get("notify_new_courseware", False),
            }
        except:
            pass
        return result
    raise HTTPException(status_code=401, detail="用户名或密码错误")

@app.get("/api/user/me", tags=["用户信息"])
async def get_user_info(request: Request):
    user_data = get_current_user(request)
    return user_data

# ==================== 用户设置/偏好 API (D-15, D-16) ====================
@app.get("/api/settings", tags=["用户设置"])
async def get_settings(request: Request):
    """获取当前用户的偏好设置"""
    user_data = get_current_user(request)
    user_id = user_data.get("user_id", "")
    if not user_id or user_id == "guest":
        return {"success": False, "message": "请先登录"}
    try:
        settings = data_store.get_user_settings(user_id)
        return {"success": True, "data": settings}
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.put("/api/settings", tags=["用户设置"])
async def update_settings(request: Request):
    """更新当前用户的偏好设置"""
    user_data = get_current_user(request)
    user_id = user_data.get("user_id", "")
    if not user_id or user_id == "guest":
        raise HTTPException(status_code=403, detail="请先登录")
    try:
        body = await request.json()
        # 过滤掉 None 值，只更新提供的字段
        updates = {k: v for k, v in body.items() if v is not None}
        if not updates:
            return {"success": False, "message": "未提供任何更新字段"}
        settings = data_store.update_user_settings(user_id, updates)
        return {"success": True, "message": "设置已保存", "data": settings}
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.get("/", tags=["首页"])
async def root():
    return FileResponse(str(STATIC_DIR / "index.html"))

@app.get("/api/dashboard", tags=["仪表盘数据"])
async def dashboard_data(request: Request):
    user_data = get_current_user(request)
    role = user_data.get("role", "student")
    
    if role == "teacher":
        return data_store.get_teacher_dashboard_data(user_data["user_id"])
    else:
        return data_store.get_student_dashboard_data(user_data["user_id"])


# ==================== 轮询计数 API（轻量高频调用） ====================

@app.get("/api/poll/counts", tags=["轮询计数"])
async def poll_counts(request: Request):
    """轻量轮询端点 — 教师端返回待批改数，学生端返回新作业数 + 最新批改通知"""
    user_data = get_current_user(request)
    role = user_data.get("role", "student")
    user_id = user_data.get("user_id", "")

    if not user_id or user_id == "guest":
        raise HTTPException(status_code=401, detail="请先登录")

    if role == "teacher":
        return data_store.get_polling_counts_teacher(user_id)
    else:
        return data_store.get_polling_counts_student(user_id)

@app.get("/api/homeworks", tags=["作业管理"])
async def get_homeworks(request: Request):
    user_data = get_current_user(request)
    role = user_data.get("role", "student")
    
    if role == "teacher":
        return {"success": True, "data": data_store.get_all_homeworks(user_data["user_id"])}
    else:
        # 学生端：返回作业列表并附带该学生的提交状态
        student_id = user_data.get("user_id", "")
        student_class = user_data.get("class_name", "")
        all_homeworks = data_store.get_all_homeworks()
        
        # 按班级过滤
        filtered = []
        for hw in all_homeworks:
            hw_class_id = hw.get("class_id", "")
            if not hw_class_id or hw_class_id == student_class:
                created_by = hw.get("created_by", "")
                teacher = data_store.users.get(created_by) if isinstance(created_by, str) else None
                if not teacher or teacher.class_name == student_class or not hw_class_id:
                    filtered.append(hw)
        
        # 附加学生提交状态
        submissions = data_store.get_student_submissions(student_id)
        submitted_hw_ids = {}
        for sub in submissions:
            submitted_hw_ids[sub["homework_id"]] = sub
        
        for hw in filtered:
            sub = submitted_hw_ids.get(hw["homework_id"])
            if sub:
                hw["my_status"] = sub["status"]  # "submitted" or "graded"
                hw["my_score"] = sub.get("score", 0)
                hw["my_submission_id"] = sub.get("submission_id", "")
            else:
                hw["my_status"] = "pending"  # 未提交
                hw["my_score"] = 0
                hw["my_submission_id"] = ""
        
        return {"success": True, "data": filtered}

@app.get("/api/courses", tags=["课程管理"])
async def get_courses(request: Request):
    user_data = get_current_user(request)
    role = user_data.get("role", "student")
    
    if role == "teacher":
        return {"success": True, "data": data_store.get_courses(user_data.get("user_id"))}
    else:
        return {"success": True, "data": data_store.get_courses()}

@app.get("/api/homeworks/{homework_id}", tags=["作业管理"])
async def get_homework_detail(homework_id: str, request: Request):
    get_current_user(request)
    detail = data_store.get_homework_detail(homework_id)
    if not detail:
        raise HTTPException(status_code=404, detail="作业不存在")
    return {"success": True, "data": detail}

@app.post("/api/homeworks", tags=["作业管理"])
async def create_homework(request_data: CreateHomeworkRequest, req: Request):
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限创建作业")

    questions = request_data.questions or []
    file_path = request_data.file_path or ""
    file_content = request_data.file_content or ""

    # === 关键修复: 当有文件路径但题目为空时，自动 OCR+Parser 解析 ===
    parsed_questions: List[Dict] = []
    if file_path and (not questions or len(questions) == 0):
        try:
            print(f"[create_homework] 检测到文件路径但无题目，自动解析: {file_path}")
            ocr_result = ocr_agent.recognize_text(file_path=file_path)
            extracted_text = ""
            if ocr_result.get("success"):
                extracted_text = ocr_result.get("text", "")
                if not file_content:
                    file_content = extracted_text

            if extracted_text and extracted_text.strip():
                # 调用 ParserAgent 解析题目
                from agents.parser_agent import ParserAgent
                parser = ParserAgent()
                parse_result = parser.parse(extracted_text)
                if parse_result.get("success"):
                    # Parser 返回结构: {"success": True, "data": {"questions": [...], ...}}
                    if isinstance(parse_result.get("data"), dict):
                        parsed_questions = parse_result["data"].get("questions", [])
                    else:
                        parsed_questions = parse_result.get("questions", [])
                    if parsed_questions:
                        # 标准化 question_id 字段
                        for i, q in enumerate(parsed_questions):
                            if isinstance(q, dict):
                                if "question_id" not in q:
                                    q["question_id"] = q.get("id", f"q{i+1}")
                                if "correct_answer" not in q and "expected_answer" in q:
                                    q["correct_answer"] = q["expected_answer"]
                        questions = parsed_questions
                        print(f"[create_homework] 自动解析得到 {len(questions)} 道题")
        except Exception as e:
            print(f"[create_homework] 自动解析失败: {e}")
            import traceback
            traceback.print_exc()

    hw = data_store.add_homework(
        title=request_data.title,
        subject=request_data.subject,
        description=request_data.description,
        questions=questions,
        max_score=request_data.max_score,
        deadline=request_data.deadline,
        created_by=user_data.get("user_id", request_data.created_by),
        course_id=request_data.course_id,
        chapter_id=request_data.chapter_id,
        section_id=request_data.section_id,
        class_id=request_data.class_id,
        ai_mode=request_data.ai_mode or "semi_auto",
        file_content=file_content,
        file_path=file_path
    )

    return {
        "success": True,
        "homework_id": hw.homework_id,
        "auto_parsed": len(parsed_questions) > 0,
        "question_count": len(questions)
    }

@app.post("/api/homeworks/upload-file", tags=["作业管理"])
async def upload_homework_file(file: UploadFile = File(...)):
    """教师上传作业原始文件，保存到服务器并返回文件路径"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名为空")
    
    # 创建 uploads 目录
    upload_dir = os.path.join(os.path.dirname(__file__), "uploads")
    os.makedirs(upload_dir, exist_ok=True)
    
    # 生成唯一文件名
    import uuid
    ext = os.path.splitext(file.filename)[1].lower()
    saved_name = f"{uuid.uuid4().hex}{ext}"
    saved_path = os.path.join(upload_dir, saved_name)
    
    # 保存文件
    with open(saved_path, "wb") as f:
        chunk = await file.read(1024 * 1024)
        while chunk:
            f.write(chunk)
            chunk = await file.read(1024 * 1024)
    
    return {
        "success": True,
        "file_path": saved_path,
        "file_name": file.filename
    }


# ==================== 文档题目自动解析端点 ====================
@app.post("/api/homeworks/{homework_id}/parse-questions", tags=["作业管理"])
async def parse_homework_questions(homework_id: str, req: Request):
    """
    触发对作业关联文件（PDF/DOCX/图片）的 OCR + Parser 解析，提取题目
    用于：
      1) 修复历史作业（有 file_path 但 questions 为空的情况）
      2) 教师手动重新解析（文件被替换后）
    """
    user_data = get_current_user(req)
    # 教师/学生均可触发（学生打开空题目时自动调用）

    hw = data_store.homeworks.get(homework_id)
    if not hw:
        raise HTTPException(status_code=404, detail="作业不存在")

    file_path = getattr(hw, 'file_path', '') or ''
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="该作业未上传文件或文件已丢失")

    try:
        # 1) OCR 提取文本
        ocr_result = ocr_agent.recognize_text(file_path=file_path)
        if not ocr_result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=f"OCR 识别失败: {ocr_result.get('error', '未知错误')}。请确认文件格式（PDF/DOCX/图片）或联系管理员"
            )
        extracted_text = ocr_result.get("text", "")
        if not extracted_text or not extracted_text.strip():
            raise HTTPException(
                status_code=400,
                detail="文件识别为空（可能为扫描件无文字或文件损坏），请手动添加题目"
            )

        # 2) Parser 解析为题目
        from agents.parser_agent import ParserAgent
        parser = ParserAgent()
        parse_result = parser.parse(extracted_text)
        if not parse_result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=f"题目解析失败: {parse_result.get('error', '未知错误')}"
            )

        # Parser 返回结构: {"success": True, "data": {"questions": [...], ...}}
        questions = []
        if isinstance(parse_result.get("data"), dict):
            questions = parse_result["data"].get("questions", [])
        if not questions and "questions" in parse_result:
            questions = parse_result["questions"]
        if not questions:
            raise HTTPException(
                status_code=400,
                detail="未能从文件中识别出题目，请检查文件内容或手动添加"
            )

        # 标准化 question_id 字段（Parser 用 id，前端用 question_id）
        for i, q in enumerate(questions):
            if isinstance(q, dict):
                if "question_id" not in q:
                    q["question_id"] = q.get("id", f"q{i+1}")
                # 字段名兼容: expected_answer -> correct_answer
                if "correct_answer" not in q and "expected_answer" in q:
                    q["correct_answer"] = q["expected_answer"]

        # 3) 更新作业
        data_store.update_homework(
            homework_id,
            questions=questions,
            file_content=extracted_text
        )

        return {
            "success": True,
            "homework_id": homework_id,
            "question_count": len(questions),
            "questions": questions,
            "file_content_length": len(extracted_text)
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"解析异常: {str(e)}")


@app.get("/api/homeworks/{homework_id}/download-file", tags=["作业管理"])
async def download_homework_file(homework_id: str, req: Request):
    """学生端下载作业的原始上传文件"""
    get_current_user(req)
    detail = data_store.get_homework_detail(homework_id)
    if not detail:
        raise HTTPException(status_code=404, detail="作业不存在")
    
    file_path = detail.get("file_path", "")
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在或已被删除")
    
    # 获取原始文件名（从作业数据或文件名推断）
    original_name = os.path.basename(file_path)
    # 尝试从文件名的 UUID 部分推断原始扩展名
    content_type, _ = mimetypes.guess_type(file_path)
    if not content_type:
        content_type = "application/octet-stream"
    
    return FileResponse(
        path=file_path,
        media_type=content_type,
        filename=original_name,
        headers={
            "Content-Disposition": f'attachment; filename="{original_name}"'
        }
    )

@app.put("/api/homeworks/{homework_id}", tags=["作业管理"])
async def update_homework(homework_id: str, request_data: dict, req: Request):
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限更新作业")
    
    success = data_store.update_homework(homework_id, **request_data)
    if not success:
        raise HTTPException(status_code=404, detail="作业不存在")
    
    return {"success": True}

@app.delete("/api/homeworks/{homework_id}", tags=["作业管理"])
async def delete_homework(homework_id: str, req: Request):
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限删除作业")
    
    success = data_store.delete_homework(homework_id)
    if not success:
        raise HTTPException(status_code=404, detail="作业不存在")
    
    return {"success": True}

@app.post("/api/submissions", tags=["作业提交"])
async def submit_homework(request_data: SubmitHomeworkRequest, req: Request):
    user_data = get_current_user(req)
    if user_data.get("role") != "student":
        raise HTTPException(status_code=403, detail="无权限提交作业")
    
    sub = data_store.add_submission(
        homework_id=request_data.homework_id,
        student_id=request_data.student_id,
        answers=request_data.answers
    )
    
    return {"success": True, "submission_id": sub.submission_id}

@app.get("/api/submissions", tags=["作业提交"])
async def get_submissions(homework_id: Optional[str] = None, req: Request = None):
    user_data = get_current_user(req)
    
    if user_data.get("role") == "teacher":
        if homework_id:
            return {"success": True, "data": data_store.get_submissions_by_homework(homework_id)}
        else:
            raise HTTPException(status_code=400, detail="需要提供作业ID")
    else:
        return {"success": True, "data": data_store.get_student_submissions(user_data["user_id"])}

@app.get("/api/submissions/{submission_id}", tags=["作业提交"])
async def get_submission_detail(submission_id: str, req: Request):
    get_current_user(req)
    detail = data_store.get_submission_detail(submission_id)
    if not detail:
        raise HTTPException(status_code=404, detail="提交记录不存在")
    return {"success": True, "data": detail}

@app.post("/api/grade", tags=["批改中心"])
async def grade_submission(request_data: GradeRequest, req: Request):
    """
    作业批改端点（双模式）:
      - auto_grade=false（默认）: 教师手动批改，存储分数/反馈
      - auto_grade=true: 触发 LangGraph workflow 进行 AI 自动批改
    """
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限批改作业")

    # ==================== 模式 2：AI 自动批改 ====================
    if getattr(request_data, 'auto_grade', False):
        try:
            # 读取 submission 内容
            sub_detail = data_store.get_submission_detail(request_data.submission_id)
            if not sub_detail:
                raise HTTPException(status_code=404, detail="提交记录不存在")

            # 合并答案文本为 homework_content
            answers = sub_detail.get("answers", [])
            if isinstance(answers, list):
                parts = []
                for a in answers:
                    if isinstance(a, dict):
                        ans_text = a.get("answer", "")
                        qid = a.get("question_id", "")
                        if ans_text:
                            parts.append(f"{qid}. {ans_text}" if qid else ans_text)
                    elif isinstance(a, str):
                        parts.append(a)
                homework_content = "\n".join(parts)
            else:
                homework_content = str(answers)

            # 合并 OCR 文本（如有）
            ocr_content = sub_detail.get("content", "")
            if ocr_content and ocr_content != homework_content:
                homework_content = (ocr_content + "\n" + homework_content).strip()

            if not homework_content.strip():
                raise HTTPException(status_code=400, detail="提交内容为空，无法 AI 批改")

            # 读取作业以获取学科
            hw_detail = data_store.get_homework_detail(sub_detail["homework_id"])
            subject = hw_detail.get("subject", "") if hw_detail else ""

            # 触发 LangGraph workflow
            from workflow.grading_workflow import run_grading_workflow
            result = await run_grading_workflow(
                homework_content=homework_content,
                homework_id=sub_detail["homework_id"],
                student_id=sub_detail["student_id"],
                user_id=user_data.get("user_id"),
                subject=subject
            )

            if not result.get("success"):
                raise HTTPException(status_code=500, detail=f"AI 批改失败: {result.get('error', '未知错误')}")

            # 从 workflow 结果中提取分数/评语
            report = result.get("report", {})
            summary = report.get("summary", {})
            if isinstance(summary, dict):
                earned = summary.get("earned_score", 0)
                feedback = report.get("overall_feedback", report.get("feedback", ""))
                ai_analysis = report.get("detailed_analysis", json.dumps(report, ensure_ascii=False)[:500])
            else:
                earned = 0
                feedback = str(summary)[:500]
                ai_analysis = json.dumps(report, ensure_ascii=False)[:500]

            # 存储批改结果
            data_store.grade_submission(
                submission_id=request_data.submission_id,
                score=int(earned),
                feedback=feedback,
                ai_analysis=ai_analysis
            )

            return {
                "success": True,
                "mode": "ai_auto",
                "score": int(earned),
                "feedback": feedback,
                "ai_analysis": ai_analysis,
                "full_report": report
            }
        except HTTPException:
            raise
        except Exception as e:
            import traceback
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=f"AI 批改异常: {str(e)}")

    # ==================== 模式 1：教师手动批改（保留原行为）====================
    success = data_store.grade_submission(
        submission_id=request_data.submission_id,
        score=request_data.score,
        feedback=request_data.feedback,
        ai_analysis=request_data.ai_analysis
    )

    if not success:
        raise HTTPException(status_code=404, detail="提交记录不存在")

    return {"success": True, "mode": "manual"}

@app.get("/api/knowledge_points", tags=["知识库"])
async def get_knowledge_points(subject: Optional[str] = None, req: Request = None):
    get_current_user(req)
    return {"success": True, "data": data_store.get_knowledge_points(subject)}

@app.delete("/api/knowledge_points/{point_id}", tags=["知识库"])
async def delete_knowledge_point(point_id: str, req: Request):
    get_current_user(req)
    try:
        success = data_store.delete_knowledge_point(point_id)
        if success:
            return {"success": True, "message": "知识点已删除"}
        else:
            return {"success": False, "message": "知识点不存在"}
    except Exception as e:
        return {"success": False, "message": f"删除失败: {str(e)}"}

@app.get("/api/analysis/grades", tags=["数据分析"])
async def get_grade_analysis(req: Request):
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限查看数据分析")
    
    return {"success": True, "data": data_store.get_grade_analysis()}

@app.get("/api/analysis/knowledge", tags=["数据分析"])
async def get_knowledge_analysis(req: Request):
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限查看数据分析")
    
    return {"success": True, "data": data_store.get_knowledge_mastery()}

@app.get("/api/analysis/errors", tags=["数据分析"])
async def get_error_analysis(req: Request):
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限查看数据分析")
    
    return {"success": True, "data": data_store.get_error_analysis()}

@app.post("/api/task", tags=["任务队列"])
async def create_task(content: str, subject: str = None):
    task_id = task_queue.add_task(content, subject)
    return {"success": True, "task_id": task_id}

@app.get("/api/task/{task_id}", tags=["任务队列"])
async def get_task(task_id: str):
    task = task_queue.get_task(task_id)
    if not task:
        return {"success": False, "error": "Task not found"}
    return {
        "success": True,
        "task": {
            "task_id": task.task_id,
            "status": task.status.value,
            "progress": task.progress,
            "current_step": task.current_step,
            "subject": task.subject,
            "result": task.result,
            "error": task.error,
            "rag_results_count": task.rag_results_count,
            "rag_used": task.rag_used
        }
    }

# 教师端/学生端页面路由 — 直接服务静态HTML文件，支持页面间导航
@app.get("/teacher_dashboard", tags=["教师端页面"])
async def teacher_dashboard_page():
    return FileResponse(str(STATIC_DIR / "teacher/dashboard.html"))

@app.get("/teacher_homework", tags=["教师端页面"])
async def teacher_homework_page():
    return FileResponse(str(STATIC_DIR / "teacher/homework.html"))

@app.get("/teacher_grading", tags=["教师端页面"])
async def teacher_grading_page():
    return FileResponse(str(STATIC_DIR / "teacher/grading.html"))

@app.get("/teacher_knowledge", tags=["教师端页面"])
async def teacher_knowledge_page():
    return FileResponse(str(STATIC_DIR / "teacher/knowledge.html"))

@app.get("/teacher_analysis", tags=["教师端页面"])
async def teacher_analysis_page():
    return FileResponse(str(STATIC_DIR / "teacher/analysis.html"))

@app.get("/student_overview", tags=["学生端页面"])
async def student_overview_page():
    return FileResponse(str(STATIC_DIR / "student/overview.html"))

@app.get("/student_homework", tags=["学生端页面"])
async def student_homework_page():
    return FileResponse(str(STATIC_DIR / "student/homework.html"))

@app.get("/student_result", tags=["学生端页面"])
async def student_result_page():
    return FileResponse(str(STATIC_DIR / "student/result.html"))

@app.get("/student_analysis", tags=["学生端页面"])
async def student_analysis_page():
    return FileResponse(str(STATIC_DIR / "student/analysis.html"))

@app.get("/student_knowledge", tags=["学生端页面"])
async def student_knowledge_page():
    return FileResponse(str(STATIC_DIR / "student/knowledge.html"))

@app.get("/student_wrongbook", tags=["学生端页面"])
async def student_wrongbook_page():
    return FileResponse(str(STATIC_DIR / "student/wrongbook.html"))

@app.get("/student_collections", tags=["学生端页面"])
async def student_collections_page():
    return FileResponse(str(STATIC_DIR / "student/collections.html"))

# ==================== 通用功能页面 ====================
@app.get("/ai_chat", tags=["通用页面"])
async def ai_chat_page():
    return FileResponse(str(STATIC_DIR / "ai_chat.html"))

@app.get("/ai_analysis", tags=["通用页面"])
async def ai_analysis_page():
    return FileResponse(str(STATIC_DIR / "ai_analysis.html"))

@app.get("/about", tags=["通用页面"])
async def about_page():
    return FileResponse(str(STATIC_DIR / "about.html"))

@app.get("/dashboard", tags=["通用页面"])
async def dashboard_page():
    return FileResponse(str(STATIC_DIR / "dashboard.html"))

@app.get("/upload", tags=["通用页面"])
async def upload_page():
    return FileResponse(str(STATIC_DIR / "upload.html"))

# ==================== 认证API ====================
@app.post("/api/auth/login", tags=["用户认证"])
async def auth_login(request: LoginRequest):
    result = data_store.login(request.username, request.password)
    if result:
        return result
    raise HTTPException(status_code=401, detail="用户名或密码错误")

@app.post("/api/auth/register", tags=["用户认证"])
async def auth_register(request: dict):
    username = request.get("username")
    password = request.get("password")
    real_name = request.get("real_name", "")
    role = request.get("role", "student")
    class_name = request.get("class_name", "")
    
    if not username or not password:
        raise HTTPException(status_code=400, detail="用户名和密码不能为空")
    
    try:
        result = data_store.register(username, password, real_name, role, class_name)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ==================== 学生端API ====================
@app.get("/api/student/dashboard", tags=["学生端"])
async def student_dashboard(req: Request):
    user_data = get_current_user(req)
    return data_store.get_student_dashboard_data(user_data["user_id"])

@app.get("/api/student/assignments", tags=["学生端"])
async def student_assignments(status_filter: Optional[str] = None, req: Request = None):
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    student_class = user_data.get("class_name", "")
    
    all_homeworks = data_store.get_all_homeworks()
    
    # 按班级过滤
    if student_class:
        filtered = []
        for hw in all_homeworks:
            hw_class_id = hw.get("class_id", "")
            if not hw_class_id or hw_class_id == student_class:
                created_by = hw.get("created_by", "")
                teacher = data_store.users.get(created_by) if isinstance(created_by, str) else None
                if not teacher or teacher.class_name == student_class or not hw_class_id:
                    filtered.append(hw)
    else:
        filtered = all_homeworks
    
    # 附加学生提交状态
    submissions = data_store.get_student_submissions(student_id)
    submitted_hw_ids = {}
    for sub in submissions:
        submitted_hw_ids[sub["homework_id"]] = sub
    
    for hw in filtered:
        sub = submitted_hw_ids.get(hw["homework_id"])
        if sub:
            hw["my_status"] = sub["status"]
            hw["my_score"] = sub.get("score", 0)
        else:
            hw["my_status"] = "pending"
            hw["my_score"] = 0
    
    # 按 status_filter 过滤
    if status_filter and status_filter != "all":
        if status_filter == "pending":
            filtered = [hw for hw in filtered if hw.get("my_status") == "pending"]
        elif status_filter == "submitted":
            filtered = [hw for hw in filtered if hw.get("my_status") == "submitted"]
        elif status_filter == "graded":
            filtered = [hw for hw in filtered if hw.get("my_status") == "graded"]
    
    return filtered

@app.get("/api/student/assignments/{assignment_id}", tags=["学生端"])
async def student_assignment_detail(assignment_id: str, req: Request):
    get_current_user(req)
    detail = data_store.get_homework_detail(assignment_id)
    if not detail:
        return {"questions": [], "title": "作业详情"}
    return detail

@app.post("/api/student/submit", tags=["学生端"])
async def student_submit(request_data: dict, req: Request):
    user_data = get_current_user(req)
    assignment_id = request_data.get("assignment_id")
    answers = request_data.get("answers", [])
    
    submission = data_store.add_submission(
        homework_id=assignment_id,
        student_id=user_data["user_id"],
        answers=answers
    )
    return {"success": True, "submission_id": submission.submission_id}

@app.get("/api/student/submissions", tags=["学生端"])
async def student_submissions(req: Request):
    user_data = get_current_user(req)
    submissions = data_store.get_student_submissions(user_data["user_id"])
    return submissions

@app.get("/api/student/submissions/{submission_id}", tags=["学生端"])
async def student_submission_detail(submission_id: str, req: Request):
    get_current_user(req)
    detail = data_store.get_submission_detail(submission_id)
    if not detail:
        raise HTTPException(status_code=404, detail="提交记录不存在")
    return detail

@app.get("/api/student/wrong-questions", tags=["学生端"])
async def student_wrong_questions(req: Request):
    try:
        user_data = get_current_user(req)
        student_id = user_data.get("user_id", "")
        items = data_store.get_wrong_book_items(student_id)
        return {"success": True, "data": items}
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.get("/api/student/wrong-questions/stats", tags=["学生端"])
async def student_wrong_questions_stats(req: Request):
    try:
        user_data = get_current_user(req)
        student_id = user_data.get("user_id", "")
        items = data_store.get_wrong_book_items(student_id)
        total = len(items)
        reviewed = sum(1 for item in items if item.get("review_status") == "reviewed")
        mastery_rate = round((reviewed / total) * 100, 1) if total > 0 else 0
        return {"total": total, "reviewed": reviewed, "mastery_rate": mastery_rate}
    except Exception:
        return {"total": 0, "reviewed": 0, "mastery_rate": 0}


# ==================== 错题本操作端点（前端调用）====================
@app.post("/api/student/wrong-questions/{item_id}/resolve", tags=["学生端"])
async def resolve_wrong_question(item_id: str, req: Request):
    """
    标记错题为已掌握（review_status -> 'resolved'）
    兼容前端 student_wrongbook.html 的「已掌握」按钮
    """
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")

    # 验证该错题属于当前学生
    items = data_store.get_wrong_book_items(student_id)
    if not any(item["item_id"] == item_id for item in items):
        raise HTTPException(status_code=404, detail="错题记录不存在或无权访问")

    success = data_store.mark_wrong_resolved(item_id)
    if not success:
        raise HTTPException(status_code=500, detail="更新失败")
    return {"success": True, "message": "已标记为掌握"}


@app.delete("/api/student/wrong-questions/{item_id}", tags=["学生端"])
async def delete_wrong_question(item_id: str, req: Request):
    """
    删除错题本条目
    兼容前端 student_wrongbook.html 的「删除」按钮
    """
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")

    # 验证该错题属于当前学生
    items = data_store.get_wrong_book_items(student_id)
    if not any(item["item_id"] == item_id for item in items):
        raise HTTPException(status_code=404, detail="错题记录不存在或无权访问")

    success = data_store.remove_wrong_item(item_id)
    if not success:
        raise HTTPException(status_code=500, detail="删除失败")
    return {"success": True, "message": "已删除"}


@app.delete("/api/student/knowledge-favorites/{collection_id}", tags=["学生端"])
async def delete_knowledge_favorite(collection_id: str, req: Request):
    """
    删除收藏
    兼容前端 student_collections.html 的「取消收藏」按钮
    """
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")

    # 验证该收藏属于当前学生
    collections = data_store.get_collections(student_id)
    if not any(c["collection_id"] == collection_id for c in collections):
        raise HTTPException(status_code=404, detail="收藏记录不存在或无权访问")

    success = data_store.remove_collection(collection_id)
    if not success:
        raise HTTPException(status_code=500, detail="删除失败")
    return {"success": True, "message": "已取消收藏"}


@app.get("/api/student/knowledge-favorites", tags=["学生端"])
async def student_knowledge_favorites(req: Request):
    try:
        user_data = get_current_user(req)
        student_id = user_data.get("user_id", "")
        items = data_store.get_collections(student_id)
        return {"success": True, "data": items}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/student/knowledge", tags=["学生端"])
async def student_knowledge(req: Request):
    try:
        get_current_user(req)
        items = data_store.get_knowledge_points()
        return {"success": True, "data": items}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/student/knowledge/stats", tags=["学生端"])
async def student_knowledge_stats(req: Request):
    try:
        get_current_user(req)
        items = data_store.get_knowledge_points()
        # 按 subject 统计数量
        subject_counts = {}
        for item in items:
            subject = item.get("subject", "其他")
            subject_counts[subject] = subject_counts.get(subject, 0) + 1
        total = len(items)
        return {"total": total, "by_subject": subject_counts}
    except Exception:
        return {"total": 0, "by_subject": {}}

@app.get("/api/student/analysis/score-trend", tags=["学生端"])
async def student_score_trend(req: Request):
    try:
        user_data = get_current_user(req)
        student_id = user_data.get("user_id", "")
        submissions = data_store.get_student_submissions(student_id)
        # 按时间排序，提取成绩趋势
        graded = [s for s in submissions if s.get("status") == "graded" and s.get("score", 0) > 0]
        graded.sort(key=lambda x: x.get("submission_time", ""), reverse=True)
        trend_data = []
        for sub in graded:
            trend_data.append({
                "date": sub.get("submission_time", ""),
                "score": sub.get("score", 0),
                "max_score": sub.get("max_score", 100),
                "title": sub.get("title", ""),
                "subject": sub.get("subject", ""),
                "accuracy": round((sub.get("score", 0) / sub.get("max_score", 100)) * 100, 1) if sub.get("max_score", 100) > 0 else 0
            })
        return {"success": True, "data": trend_data}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/student/analysis/knowledge-mastery", tags=["学生端"])
async def student_knowledge_mastery(req: Request):
    try:
        get_current_user(req)
        mastery_data = data_store.get_knowledge_mastery()
        return {"success": True, "data": mastery_data}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/student/analysis/weak-points", tags=["学生端"])
async def student_weak_points(req: Request):
    try:
        get_current_user(req)
        error_data = data_store.get_error_analysis()
        return {"success": True, "data": error_data}
    except Exception:
        return {"success": True, "data": []}

@app.post("/api/student/ai-chat", tags=["学生端"])
async def student_ai_chat(request_data: dict, req: Request):
    get_current_user(req)
    question = request_data.get("question", "")
    context_raw = request_data.get("context", {})

    from utils.llm_client import LLMClient
    llm_client = LLMClient()

    try:
        # 解析上下文（安全：使用 json.loads，禁止 eval）
        context = {}
        if isinstance(context_raw, dict):
            context = context_raw
        elif isinstance(context_raw, str):
            if not context_raw.strip():
                context = {}
            else:
                try:
                    context = json.loads(context_raw)
                    if not isinstance(context, dict):
                        context = {"_raw": str(context)[:500]}
                except (ValueError, TypeError):
                    # JSON 解析失败：当作文本（截断防注入）
                    context = {"_raw_text": context_raw[:500]}

        # 构建系统提示词，包含上下文信息
        system_prompt = "你是一个智能学习助手，擅长解答管理科学与应用相关问题，包括管理学原理、决策理论、组织行为学、战略管理、人力资源管理、市场营销、运营管理和财务管理等领域。"

        if context:
            context_info = []
            if context.get('score'):
                context_info.append(f"当前作业得分：{context['score']}分")
            if context.get('wrongQuestions') and isinstance(context['wrongQuestions'], list) and len(context['wrongQuestions']) > 0:
                wrong_count = len(context['wrongQuestions'])
                context_info.append(f"本次作业有{wrong_count}道错题")
                for i, q in enumerate(context['wrongQuestions'][:3], 1):
                    if not isinstance(q, dict):
                        continue
                    if q.get('title'):
                        context_info.append(f"第{q.get('number', i)}题：{str(q['title'])[:30]}...")
                    if q.get('feedback'):
                        context_info.append(f"  错误分析：{str(q['feedback'])[:50]}...")

            if context_info:
                system_prompt += "\n\n学生当前学习情况：\n" + "\n".join(context_info)

        system_prompt += "\n\n请根据学生的答题情况，提供针对性的回答和建议。"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question}
        ]

        response = llm_client.chat(messages)
        if response and response.choices:
            content = response.choices[0].message.content
            return {"answer": content}
        return {"answer": "抱歉，无法生成回复。"}
    except Exception as e:
        print(f"LLM调用失败: {e}")
        return {"answer": "抱歉，无法生成回复。"}

# 预设题库：按管理学知识点分类的练习题（D-19 已从数据结构迁移到管理科学）
QUESTION_BANK = {
    "管理学基础": [
        {"question_type": "single_choice", "content": "以下哪位学者被称为「科学管理之父」？", "options": [{"label": "A", "text": "亨利·法约尔"}, {"label": "B", "text": "弗雷德里克·泰勒"}, {"label": "C", "text": "马克斯·韦伯"}, {"label": "D", "text": "彼得·德鲁克"}], "reference_answer": "B", "score": 10},
        {"question_type": "single_choice", "content": "管理学中的「管理的四大职能」不包括以下哪项？", "options": [{"label": "A", "text": "计划"}, {"label": "B", "text": "组织"}, {"label": "C", "text": "营销"}, {"label": "D", "text": "控制"}], "reference_answer": "C", "score": 10},
        {"question_type": "short_answer", "content": "请阐述泰勒科学管理理论的核心思想和主要内容。", "options": [], "reference_answer": "泰勒科学管理理论的核心是通过科学方法提高劳动生产率。主要内容包括：工作定额原理（制定合理的日工作量）、标准化原理（工具和操作方法标准化）、能力与工作相适应（工人选择与培训）、差别计件工资制（按完成定额情况支付工资）、计划职能与执行职能分离。该理论强调用科学替代经验。", "score": 15},
        {"question_type": "single_choice", "content": "法约尔提出的管理十四条原则属于哪一管理学流派？", "options": [{"label": "A", "text": "科学管理学派"}, {"label": "B", "text": "一般管理理论"}, {"label": "C", "text": "行为科学学派"}, {"label": "D", "text": "系统管理学派"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请简述霍桑实验的主要发现及其对管理学发展的影响。", "options": [], "reference_answer": "霍桑实验由梅奥主持，主要发现：1）工人是「社会人」而非纯粹的「经济人」，除物质利益外还有社会心理需求；2）企业中存在着非正式组织，对成员行为有重要影响；3）新型领导能力在于提高工人满足度，从而激发士气。影响：开创了行为科学学派，标志着管理学从以「物」为中心转向以「人」为中心。", "score": 15},
    ],
    "决策理论": [
        {"question_type": "single_choice", "content": "在不确定型决策中，最悲观的决策准则是？", "options": [{"label": "A", "text": "乐观准则（大中取大）"}, {"label": "B", "text": "悲观准则（小中取大）"}, {"label": "C", "text": "最小后悔值准则"}, {"label": "D", "text": "等概率准则"}], "reference_answer": "B", "score": 10},
        {"question_type": "single_choice", "content": "西蒙提出的「有限理性」决策模型认为，决策者追求的是？", "options": [{"label": "A", "text": "最优方案"}, {"label": "B", "text": "最满意方案"}, {"label": "C", "text": "风险最小方案"}, {"label": "D", "text": "收益最大方案"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请比较程序化决策与非程序化决策的区别，并各举一个例子。", "options": [], "reference_answer": "程序化决策：针对重复出现、结构良好的问题，可以按照固定程序或规则来处理的决策。例：员工请假审批、物资采购。非程序化决策：针对新颖、无结构、不常出现的问题，没有固定程序可循。例：企业并购、重大战略调整。区别在于：程序化决策可标准化、可授权、风险低；非程序化决策需要高层参与、依赖判断力和创造力。", "score": 15},
        {"question_type": "single_choice", "content": "决策树中，方形节点通常表示什么？", "options": [{"label": "A", "text": "决策节点"}, {"label": "B", "text": "状态节点"}, {"label": "C", "text": "结果节点"}, {"label": "D", "text": "概率节点"}], "reference_answer": "A", "score": 10},
        {"question_type": "short_answer", "content": "某企业拟投资一个项目，有三种方案可选：A方案收益确定500万；B方案有70%概率收益800万、30%概率收益200万；C方案有50%概率收益1200万、50%概率收益0。请用期望值法决策。", "options": [], "reference_answer": "B方案期望值 = 0.7×800 + 0.3×200 = 560 + 60 = 620万；C方案期望值 = 0.5×1200 + 0.5×0 = 600万；A方案确定收益 500万。比较：620 > 600 > 500，因此选择B方案为最优。", "score": 15},
    ],
    "组织行为学": [
        {"question_type": "single_choice", "content": "马斯洛需求层次理论中，最高层次的需求是？", "options": [{"label": "A", "text": "安全需求"}, {"label": "B", "text": "尊重需求"}, {"label": "C", "text": "社交需求"}, {"label": "D", "text": "自我实现需求"}], "reference_answer": "D", "score": 10},
        {"question_type": "single_choice", "content": "赫兹伯格双因素理论中，「激励因素」主要与什么相关？", "options": [{"label": "A", "text": "工作环境"}, {"label": "B", "text": "工资待遇"}, {"label": "C", "text": "工作内容本身"}, {"label": "D", "text": "人际关系"}], "reference_answer": "C", "score": 10},
        {"question_type": "short_answer", "content": "请阐述期望理论（弗鲁姆）的核心公式及其管理启示。", "options": [], "reference_answer": "期望理论公式：M（激励力）= V（效价）× E（期望值）。效价是个人对达成目标后获得奖励的价值评价；期望值是个人对努力能达到绩效的主观概率。管理启示：1）设定明确可达的绩效目标；2）将奖励与绩效紧密挂钩；3）了解员工的个体需求差异，提供差异化奖励；4）增强员工对自己能力的信心。", "score": 15},
        {"question_type": "single_choice", "content": "麦格雷戈的X理论和Y理论中，Y理论对人性的基本假设是？", "options": [{"label": "A", "text": "人天生厌恶工作"}, {"label": "B", "text": "人需要强制和惩罚"}, {"label": "C", "text": "人愿意承担责任和自我指导"}, {"label": "D", "text": "人只追求经济报酬"}], "reference_answer": "C", "score": 10},
        {"question_type": "short_answer", "content": "请比较正式组织与非正式组织的特征和作用。", "options": [], "reference_answer": "正式组织：有明确的目标、结构和制度，通过正式权力链协调成员行为，追求效率。非正式组织：自发形成，以情感和共同兴趣为纽带，有其行为规范和影响力。作用：正面—满足成员社交需求、促进信息沟通、增强凝聚力；负面—可能抵制变革、传播谣言、降低正式组织效率。管理者应引导非正式组织发挥积极作用。", "score": 15},
    ],
    "战略管理": [
        {"question_type": "single_choice", "content": "波特五力模型不包括以下哪一力？", "options": [{"label": "A", "text": "供应商议价能力"}, {"label": "B", "text": "政府政策影响"}, {"label": "C", "text": "潜在进入者威胁"}, {"label": "D", "text": "替代品威胁"}], "reference_answer": "B", "score": 10},
        {"question_type": "single_choice", "content": "SWOT分析中，OT表示什么？", "options": [{"label": "A", "text": "优势和劣势"}, {"label": "B", "text": "机会和威胁"}, {"label": "C", "text": "组织和团队"}, {"label": "D", "text": "目标和任务"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请详细解释波特的三种通用竞争战略（成本领先、差异化、集中化）。", "options": [], "reference_answer": "成本领先战略：通过规模经济、技术改进、成本控制等手段，使企业总成本低于竞争对手，以低价获取市场份额。差异化战略：通过产品、服务、品牌等独特价值，使消费者愿意支付溢价，如苹果的创新设计。集中化战略：聚焦特定细分市场或地域，在狭窄市场上实现成本领先或差异化，如服务特定行业的咨询公司。企业应避免「夹在中间」—即没有明确的战略定位。", "score": 15},
        {"question_type": "single_choice", "content": "波士顿矩阵（BCG矩阵）中，「金牛」类业务的特点是？", "options": [{"label": "A", "text": "高增长、高份额"}, {"label": "B", "text": "高增长、低份额"}, {"label": "C", "text": "低增长、高份额"}, {"label": "D", "text": "低增长、低份额"}], "reference_answer": "C", "score": 10},
        {"question_type": "short_answer", "content": "请用PEST分析法对一个行业的外部宏观环境进行分析框架。", "options": [], "reference_answer": "PEST分析框架包含四个维度：P（政治法律）—产业政策、税法、劳动法规、稳定性等；E（经济）—GDP增速、利率、通胀、汇率、消费者信心等；S（社会文化）—人口结构、生活方式、教育水平、消费习惯等；T（技术）—新技术应用、研发投入、技术转移速度等。以零售行业为例：P—电商法规完善，E—消费降级趋势，S—移动购物习惯普及，T—AI和大数据驱动的个性化推荐。", "score": 15},
    ],
    "人力资源管理": [
        {"question_type": "single_choice", "content": "人力资源规划的第一步是？", "options": [{"label": "A", "text": "人力资源供给预测"}, {"label": "B", "text": "人力资源需求预测"}, {"label": "C", "text": "制定招聘计划"}, {"label": "D", "text": "人力资源现状盘点"}], "reference_answer": "D", "score": 10},
        {"question_type": "single_choice", "content": "KPI（关键绩效指标）考核方法的核心思想是？", "options": [{"label": "A", "text": "全面评价员工所有表现"}, {"label": "B", "text": "聚焦影响企业成功的关键因素"}, {"label": "C", "text": "由同事相互评价"}, {"label": "D", "text": "只看最终结果不考虑过程"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请阐述360度绩效考核法的优缺点。", "options": [], "reference_answer": "优点：1）多角度反馈更全面客观（上级、同事、下属、客户、自评）；2）增强员工的自我认知和发展动力；3）促进团队沟通和文化建设。缺点：1）实施成本高、时间长；2）可能成为「人缘测试」而非真实能力评估；3）如果匿名性不足会导致报复或虚假反馈；4）反馈信息过多可能让员工困惑。适用于组织发展阶段和人才培养场景。", "score": 15},
        {"question_type": "single_choice", "content": "人员培训需求分析的三个层次是？", "options": [{"label": "A", "text": "个人、家庭、社会"}, {"label": "B", "text": "组织、任务、个人"}, {"label": "C", "text": "知识、技能、态度"}, {"label": "D", "text": "过去、现在、未来"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请分析宽带薪酬与传统窄带薪酬的区别及适用场景。", "options": [], "reference_answer": "传统窄带薪酬：层级多、薪等密集、级差小、强调职位等级。宽带薪酬：层级少（通常4-8个）、薪幅宽（同一级别的薪酬跨度可达200%-300%）、淡化职位等级、强调能力和绩效。区别：窄带薪酬晋升激励强但僵化，适合官僚/层级分明的组织；宽带薪酬灵活，鼓励横向发展和能力提升，适合扁平化、创新驱动型组织，如科技公司。", "score": 15},
    ],
    "市场营销": [
        {"question_type": "single_choice", "content": "4P营销组合理论不包括以下哪项？", "options": [{"label": "A", "text": "产品（Product）"}, {"label": "B", "text": "价格（Price）"}, {"label": "C", "text": "人员（People）"}, {"label": "D", "text": "渠道（Place）"}], "reference_answer": "C", "score": 10},
        {"question_type": "single_choice", "content": "产品生命周期中，销量快速增长、利润由负转正的阶段是？", "options": [{"label": "A", "text": "导入期"}, {"label": "B", "text": "成长期"}, {"label": "C", "text": "成熟期"}, {"label": "D", "text": "衰退期"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请阐述STP营销战略的三个步骤及其意义。", "options": [], "reference_answer": "STP战略包括：S（市场细分）—按照地理、人口、心理、行为等变量将整体市场划分为若干子市场，发现不同消费群体需求差异；T（目标市场选择）—评估各细分市场吸引力，结合企业资源能力选择进入一个或多个细分市场；P（市场定位）—为目标市场设计和传递独特的价值主张，在消费者心目中形成差异化印象。STP是现代营销战略的核心，确保企业将有限资源聚焦于最有价值的客户群体。", "score": 15},
        {"question_type": "single_choice", "content": "消费者购买决策过程中，「信息搜索」阶段的下一个阶段是？", "options": [{"label": "A", "text": "问题认知"}, {"label": "B", "text": "方案评估"}, {"label": "C", "text": "购买决策"}, {"label": "D", "text": "购后行为"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请解释品牌权益（Brand Equity）的概念及其构成维度。", "options": [], "reference_answer": "品牌权益指品牌给产品带来的附加价值，反映在消费者对品牌的态度、行为和财务表现上。构成维度：1）品牌知名度—消费者对品牌的认知和回忆程度；2）品牌联想—消费者将品牌与特定属性或形象联系的程度；3）感知质量—消费者对产品/服务质量的主观评价；4）品牌忠诚度—消费者持续购买同一品牌的倾向；5）其他专有资产—如专利、渠道关系等。高品牌权益带来溢价能力、渠道优势和抗风险能力。", "score": 15},
    ],
    "运营管理": [
        {"question_type": "single_choice", "content": "精益生产的核心目标是？", "options": [{"label": "A", "text": "最大化库存"}, {"label": "B", "text": "消除一切浪费"}, {"label": "C", "text": "提高员工满意度"}, {"label": "D", "text": "增加产品种类"}], "reference_answer": "B", "score": 10},
        {"question_type": "single_choice", "content": "经济订货批量（EOQ）模型中，与订货量成正比的是？", "options": [{"label": "A", "text": "年持有成本"}, {"label": "B", "text": "年订购成本"}, {"label": "C", "text": "年总成本"}, {"label": "D", "text": "安全库存"}], "reference_answer": "A", "score": 10},
        {"question_type": "short_answer", "content": "请简述全面质量管理（TQM）的核心原则和实施要点。", "options": [], "reference_answer": "TQM核心原则：1）以顾客为中心—质量由顾客定义；2）全员参与—从高层到一线员工都参与质量改进；3）持续改进—通过PDCA循环（计划-执行-检查-行动）不断优化；4）过程管理—将工作视为相互关联的过程来管理；5）基于事实的决策—用数据和统计方法驱动决策。实施要点：建立质量文化、导入质量工具（鱼骨图、控制图）、设立质量目标、建立供应商合作关系。", "score": 15},
        {"question_type": "single_choice", "content": "六西格玛（Six Sigma）管理中，3.4 DPMO的含义是？", "options": [{"label": "A", "text": "每百万次机会中缺陷数为3.4"}, {"label": "B", "text": "合格率为3.4%"}, {"label": "C", "text": "需要3.4次检查"}, {"label": "D", "text": "成本降低3.4%"}], "reference_answer": "A", "score": 10},
        {"question_type": "short_answer", "content": "请比较JIT（准时制）与MRP（物料需求计划）两种生产管理方式的异同。", "options": [], "reference_answer": "相同点：都是生产与库存管理工具，追求降低库存成本和提高效率。不同点：JIT采用「拉动式」—由下游需求拉动上游生产，追求零库存，强调看板管理和供应商配合；MRP采用「推动式」—根据主生产计划和BOM计算物料需求，依赖于预测，保留一定安全库存。JIT适用于需求稳定环境，MRP适用于产品结构复杂、需求波动环境。实践中常结合使用（如Lean+ERP）。", "score": 15},
    ],
    "财务管理": [
        {"question_type": "single_choice", "content": "企业财务管理的核心目标是？", "options": [{"label": "A", "text": "利润最大化"}, {"label": "B", "text": "收入最大化"}, {"label": "C", "text": "股东财富最大化"}, {"label": "D", "text": "市场份额最大化"}], "reference_answer": "C", "score": 10},
        {"question_type": "single_choice", "content": "流动比率的计算公式是？", "options": [{"label": "A", "text": "流动资产÷流动负债"}, {"label": "B", "text": "总资产÷总负债"}, {"label": "C", "text": "净利润÷总资产"}, {"label": "D", "text": "销售收入÷总资产"}], "reference_answer": "A", "score": 10},
        {"question_type": "short_answer", "content": "请解释净现值（NPV）和内部收益率（IRR）在投资决策中的应用与区别。", "options": [], "reference_answer": "净现值（NPV）：将未来各期现金流按折现率折算为现值之和减去初始投资。NPV>0接受项目，反映项目的绝对价值。内部收益率（IRR）：使NPV=0的折现率，反映项目的收益率水平。区别：1）NPV是绝对数指标，IRR是相对数指标；2）互斥项目优先用NPV（规模效应）；3）当现金流多次变号时，可能存在多个IRR；4）再投资假设不同—NPV假设按折现率再投资，IRR假设按IRR本身再投资。", "score": 15},
        {"question_type": "single_choice", "content": "杜邦分析法中，ROE被分解为哪三个因素的乘积？", "options": [{"label": "A", "text": "毛利率×周转率×杠杆率"}, {"label": "B", "text": "净利率×资产周转率×权益乘数"}, {"label": "C", "text": "毛利率×负债率×周转率"}, {"label": "D", "text": "营业利润率×存货周转率×资产负债率"}], "reference_answer": "B", "score": 10},
        {"question_type": "short_answer", "content": "请分析财务杠杆的双刃剑效应。", "options": [], "reference_answer": "财务杠杆（债务融资）具有双刃剑效应：正面—当资产报酬率高于债务利息率时，借入资金创造了超额收益，提升股东回报率（ROE），发挥「以小博大」效应。负面—当资产报酬率低于债务利息率时，债务会侵蚀股东收益；同时债务带来固定付息压力，增加企业财务风险，经济下行时可能导致资金链断裂和破产。适度负债可以优化资本结构，过度负债会带来财务危机。", "score": 15},
    ],
}

# 关键词到题库分类的映射（D-19 已从数据结构迁移到管理科学）
TOPIC_KEYWORDS = {
    "管理学基础": ["管理", "泰勒", "法约尔", "韦伯", "管理职能", "霍桑", "管理理论", "管理思想", "科学管理"],
    "决策理论": ["决策", "决策树", "有限理性", "西蒙", "期望值", "后悔值", "乐观准则", "悲观准则", "决策准则"],
    "组织行为学": ["组织行为", "马斯洛", "赫兹伯格", "需求层次", "双因素", "期望理论", "X理论", "Y理论", "激励", "群体"],
    "战略管理": ["战略", "波特", "五力模型", "SWOT", "成本领先", "差异化", "波士顿矩阵", "PEST", "价值链", "核心竞争力"],
    "人力资源管理": ["人力资源", "HR", "KPI", "360度", "绩效", "培训", "薪酬", "宽带", "激励", "招聘"],
    "市场营销": ["营销", "4P", "STP", "品牌", "市场细分", "产品生命周期", "消费者", "定位", "渠道", "定价"],
    "运营管理": ["运营", "精益", "EOQ", "TQM", "六西格玛", "JIT", "MRP", "供应链", "质量管理", "库存"],
    "财务管理": ["财务", "NPV", "IRR", "ROE", "杜邦", "财务杠杆", "流动资产", "负债", "现金流", "投资"],
}


@app.post("/api/student/generate-questions", tags=["学生端"])
async def student_generate_questions(request_data: dict, req: Request):
    get_current_user(req)
    topic = request_data.get("topic", "综合练习")
    count = request_data.get("count", 5)
    difficulty = request_data.get("difficulty", 3)

    # 根据topic匹配题库分类
    selected_questions = None
    for category, keywords in TOPIC_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in topic.lower():
                selected_questions = QUESTION_BANK.get(category, [])
                break
        if selected_questions:
            break

    # 如果没有匹配到，从多个分类中随机抽取
    if not selected_questions:
        import random
        all_questions = []
        for qs in QUESTION_BANK.values():
            all_questions.extend(qs)
        random.shuffle(all_questions)
        selected_questions = all_questions

    # 按难度和数量筛选
    # difficulty: 1=简单(单选), 2=中等(混合), 3=困难(含简答)
    if difficulty <= 1:
        filtered = [q for q in selected_questions if q["question_type"] == "single_choice"]
    elif difficulty >= 3:
        # 困难模式：包含更多简答题
        filtered = list(selected_questions)
    else:
        filtered = list(selected_questions)

    # 取指定数量
    result = filtered[:count] if len(filtered) >= count else filtered

    return {"success": True, "questions": result}

@app.get("/api/student/generate/{format}/{filename}", tags=["学生端"])
async def student_generate_file(format: str, filename: str, req: Request):
    get_current_user(req)
    return {"success": True}

# ==================== 教师端API ====================
@app.get("/api/teacher/dashboard", tags=["教师端"])
async def teacher_dashboard_api(req: Request):
    user_data = get_current_user(req)
    return data_store.get_teacher_dashboard_data(user_data["user_id"])

@app.get("/api/teacher/assignments", tags=["教师端"])
async def teacher_assignments(req: Request):
    user_data = get_current_user(req)
    return data_store.get_all_homeworks(user_data["user_id"])

@app.get("/api/teacher/submissions", tags=["教师端"])
async def teacher_submissions(homework_id: Optional[str] = None, req: Request = None):
    try:
        user_data = get_current_user(req)
        if homework_id:
            items = data_store.get_submissions_by_homework(homework_id)
            return {"success": True, "data": items}
        else:
            # 获取该教师所有作业的提交
            homeworks = data_store.get_all_homeworks(user_data.get("user_id", ""))
            all_subs = []
            for hw in homeworks:
                subs = data_store.get_submissions_by_homework(hw["homework_id"])
                for sub in subs:
                    sub["homework_title"] = hw["title"]
                    sub["subject"] = hw["subject"]
                all_subs.extend(subs)
            all_subs.sort(key=lambda x: x.get("submission_time", ""), reverse=True)
            return {"success": True, "data": all_subs}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/teacher/knowledge", tags=["教师端"])
async def teacher_knowledge(subject: Optional[str] = None, req: Request = None):
    try:
        get_current_user(req)
        items = data_store.get_knowledge_docs()
        return {"success": True, "data": items}
    except Exception:
        return {"success": True, "data": []}

@app.post("/api/teacher/knowledge", tags=["教师端"])
async def teacher_knowledge_upload(request: Request):
    get_current_user(request)
    try:
        form = await request.form()
        file = form.get("file")
        if not file:
            return {"success": False, "message": "未上传文件"}
        title = form.get("title", file.filename.rsplit(".", 1)[0] if "." in file.filename else file.filename)
        category = form.get("category", "课件")
        course = form.get("course", "")
        # 保存到 data/knowledge_uploads/ 目录
        upload_dir = ensure_dir("data/knowledge_uploads")
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, file.filename)
        content = await file.read()
        file_size = len(content)
        with open(file_path, "wb") as f:
            f.write(content)
        # 提取文件类型
        file_type = file.filename.rsplit(".", 1)[-1].upper() if "." in file.filename else "UNKNOWN"
        # 创建知识文档记录
        doc_id = data_store.add_knowledge_doc(
            title=title,
            file_name=file.filename,
            file_path=file_path,
            file_type=file_type,
            file_size=file_size,
            category=category,
            course=course
        )
        return {"success": True, "message": "上传成功", "doc_id": doc_id}
    except Exception as e:
        return {"success": False, "message": f"上传失败: {str(e)}"}

@app.post("/api/teacher/knowledge/{doc_id}/vectorize", tags=["教师端"])
async def teacher_knowledge_vectorize(doc_id: str, req: Request):
    get_current_user(req)
    try:
        if doc_id in data_store.knowledge_docs:
            data_store.knowledge_docs[doc_id].vector_status = "processing"
            data_store._save_knowledge_docs()
        return {"success": True, "message": "向量化任务已提交"}
    except Exception:
        return {"success": True, "message": "向量化任务已提交"}

@app.delete("/api/teacher/knowledge/{doc_id}", tags=["教师端"])
async def teacher_knowledge_delete(doc_id: str, req: Request):
    get_current_user(req)
    try:
        success = data_store.delete_knowledge_doc(doc_id)
        if success:
            return {"success": True, "message": "文档已删除"}
        return {"success": True, "message": "文档已删除"}
    except Exception:
        return {"success": True, "message": "文档已删除"}

@app.get("/api/teacher/analysis/score-distribution", tags=["教师端"])
async def teacher_score_distribution(req: Request):
    try:
        get_current_user(req)
        data = data_store.get_grade_analysis()
        return {"success": True, "data": data}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/teacher/analysis/knowledge-mastery", tags=["教师端"])
async def teacher_knowledge_mastery(req: Request):
    try:
        get_current_user(req)
        data = data_store.get_knowledge_mastery()
        return {"success": True, "data": data}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/teacher/analysis/error-analysis", tags=["教师端"])
async def teacher_error_analysis(req: Request):
    try:
        get_current_user(req)
        data = data_store.get_error_analysis()
        return {"success": True, "data": data}
    except Exception:
        return {"success": True, "data": []}

@app.post("/api/teacher/submissions/{submission_id}/grade", tags=["教师端"])
async def teacher_grade_submission(submission_id: str, request_data: dict = None, req: Request = None):
    try:
        get_current_user(req)
        # 支持从请求体获取评分数据
        if request_data is None:
            request_data = {}
        score = request_data.get("score", 0)
        feedback = request_data.get("feedback", "")
        ai_analysis = request_data.get("ai_analysis", "")

        if score > 0:
            success = data_store.grade_submission(
                submission_id=submission_id,
                score=score,
                feedback=feedback,
                ai_analysis=ai_analysis
            )
            if success:
                return {"success": True, "total_score": score}
            raise HTTPException(status_code=404, detail="提交记录不存在")
        else:
            # 如果没有提供评分，返回当前提交详情供前端展示
            detail = data_store.get_submission_detail(submission_id)
            if detail:
                return {"success": True, "total_score": detail.get("score", 0), "detail": detail}
            raise HTTPException(status_code=404, detail="提交记录不存在")
    except HTTPException:
        raise
    except Exception:
        return {"success": False, "message": "批改失败"}

# ==================== 补充API端点 ====================

@app.get("/api/analysis/trend", tags=["数据分析"])
async def analysis_trend(req: Request):
    """返回学习趋势数据，复用 data_store 的成绩记录"""
    try:
        user_data = get_current_user(req)
        student_id = user_data.get("user_id", "")
        role = user_data.get("role", "student")

        if role == "student":
            submissions = data_store.get_student_submissions(student_id)
            graded = [s for s in submissions if s.get("status") == "graded" and s.get("score", 0) > 0]
            graded.sort(key=lambda x: x.get("submission_time", ""))
            trend = []
            for sub in graded:
                trend.append({
                    "date": sub.get("submission_time", ""),
                    "score": sub.get("score", 0),
                    "max_score": sub.get("max_score", 100),
                    "title": sub.get("title", ""),
                    "subject": sub.get("subject", ""),
                    "accuracy": round((sub.get("score", 0) / sub.get("max_score", 100)) * 100, 1) if sub.get("max_score", 100) > 0 else 0
                })
            return {"success": True, "data": trend}
        else:
            # 教师端：返回所有成绩记录的趋势
            grade_data = data_store.get_grade_analysis()
            return {"success": True, "data": grade_data}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/analysis/suggestion", tags=["数据分析"])
async def analysis_suggestion(req: Request):
    """返回学习建议，基于错题数据分析"""
    try:
        user_data = get_current_user(req)
        student_id = user_data.get("user_id", "")
        wrong_items = data_store.get_wrong_book_items(student_id)
        error_data = data_store.get_error_analysis()

        # 基于错题数据生成建议
        suggestions = []
        if wrong_items:
            # 按错误类型统计
            error_type_counts = {}
            for item in wrong_items:
                et = item.get("error_type", "其他")
                error_type_counts[et] = error_type_counts.get(et, 0) + 1

            # 按数量排序，找出最薄弱的错误类型
            sorted_errors = sorted(error_type_counts.items(), key=lambda x: x[1], reverse=True)
            for error_type, count in sorted_errors[:3]:
                suggestions.append({
                    "type": error_type,
                    "count": count,
                    "suggestion": f"建议重点复习{error_type}相关知识点，共有{count}道错题需要巩固。"
                })

            # 未复习的错题
            pending = sum(1 for item in wrong_items if item.get("review_status") == "pending")
            if pending > 0:
                suggestions.append({
                    "type": "复习提醒",
                    "count": pending,
                    "suggestion": f"您还有{pending}道错题未复习，建议尽快回顾。"
                })
        else:
            suggestions.append({
                "type": "整体表现",
                "count": 0,
                "suggestion": "目前没有错题记录，继续保持良好的学习状态！"
            })

        # 附加 data_store 的通用建议
        if isinstance(error_data, dict) and error_data.get("suggestion"):
            suggestions.append({
                "type": "综合建议",
                "count": 0,
                "suggestion": error_data["suggestion"]
            })

        return {"success": True, "data": suggestions}
    except Exception:
        return {"success": True, "data": []}

@app.get("/api/homework/result/{homework_id}", tags=["作业管理"])
async def homework_result(homework_id: str, req: Request):
    """返回某次作业的批改结果"""
    try:
        get_current_user(req)
        # 获取作业详情
        hw_detail = data_store.get_homework_detail(homework_id)
        if not hw_detail:
            raise HTTPException(status_code=404, detail="作业不存在")

        # 获取该作业的所有提交
        submissions = data_store.get_submissions_by_homework(homework_id)

        # 统计批改结果
        graded_subs = [s for s in submissions if s.get("status") == "graded"]
        total_submissions = len(submissions)
        graded_count = len(graded_subs)

        scores = [s.get("score", 0) for s in graded_subs if s.get("score", 0) > 0]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0
        max_score_val = max(scores) if scores else 0
        min_score_val = min(scores) if scores else 0

        return {
            "success": True,
            "data": {
                "homework_id": homework_id,
                "title": hw_detail.get("title", ""),
                "subject": hw_detail.get("subject", ""),
                "max_score": hw_detail.get("max_score", 100),
                "total_submissions": total_submissions,
                "graded_count": graded_count,
                "avg_score": avg_score,
                "max_score": max_score_val,
                "min_score": min_score_val,
                "submissions": graded_subs
            }
        }
    except HTTPException:
        raise
    except Exception:
        return {"success": False, "data": None}

# ==================== 新增 Agent API 端点 ====================

# --- 教师端：文档向量化 (VectorizationAgent) ---
@app.post("/api/teacher/knowledge/{doc_id}/vectorize-real", tags=["智能体-向量化"])
async def teacher_vectorize_real(doc_id: str, req: Request):
    """使用 VectorizationAgent 真正执行文档向量化（取代原来的占位实现）"""
    get_current_user(req)
    try:
        doc = data_store.knowledge_docs.get(doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")

        result = vectorization_agent.vectorize(
            file_path=doc.file_path,
            doc_id=doc_id,
            category=doc.category
        )

        if result.get("success"):
            doc.vectorized = result.get("index_rebuilt", False)
            doc.vector_status = result.get("status", "vectorized")
            data_store._save_knowledge_docs()

        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/teacher/vectorization-stats", tags=["智能体-向量化"])
async def teacher_vectorization_stats(req: Request):
    """获取 FAISS 索引统计信息"""
    get_current_user(req)
    return {"success": True, "data": vectorization_agent.get_index_stats()}


# --- 教师端：自动批改 (AutoGradingAgent) ---
@app.post("/api/teacher/batch-grade/{homework_id}", tags=["智能体-自动批改"])
async def teacher_batch_grade(homework_id: str, req: Request):
    """使用 AutoGradingAgent 批量自动批改作业"""
    get_current_user(req)
    result = auto_grading_agent.batch_grade(homework_id)
    return result


@app.get("/api/teacher/batch-grade/{homework_id}/preview", tags=["智能体-自动批改"])
async def teacher_batch_grade_preview(homework_id: str, req: Request):
    """预览待批改的提交（不实际批改）"""
    get_current_user(req)
    result = auto_grading_agent.preview_batch(homework_id)
    return result


# --- 教师端：抄袭检测 (PlagiarismAgent) ---
@app.get("/api/teacher/plagiarism-check/{homework_id}", tags=["智能体-抄袭检测"])
async def teacher_plagiarism_check(homework_id: str, req: Request,
                                    threshold: Optional[float] = None):
    """使用 PlagiarismAgent 检测作业抄袭"""
    get_current_user(req)
    result = plagiarism_agent.detect(homework_id, threshold)
    return result


@app.get("/api/teacher/plagiarism-check-all", tags=["智能体-抄袭检测"])
async def teacher_plagiarism_check_all(req: Request, threshold: Optional[float] = None):
    """检测所有活跃作业的抄袭情况"""
    get_current_user(req)
    result = plagiarism_agent.detect_all_pending(
        teacher_id=get_current_user(req).get("user_id"),
        threshold=threshold
    )
    return result


# --- 教师端：学习预警 (EarlyWarningAgent) ---
@app.get("/api/teacher/early-warning/class/{class_name}", tags=["智能体-学习预警"])
async def teacher_class_warning(class_name: str, req: Request):
    """获取全班学生预警汇总"""
    get_current_user(req)
    result = early_warning_agent.check_class(class_name)
    return result


@app.get("/api/teacher/early-warning/student/{student_id}", tags=["智能体-学习预警"])
async def teacher_student_warning(student_id: str, req: Request):
    """获取单个学生预警详情"""
    get_current_user(req)
    result = early_warning_agent.check_student(student_id)
    return result


# --- 学生端：智能辅导 (TutorAgent) ---
@app.post("/api/student/tutor-chat", tags=["智能体-智能辅导"])
async def student_tutor_chat(request_data: dict, req: Request):
    """使用 Qwen 大模型快速回答学生问题"""
    try:
        user_data = get_current_user(req)
    except Exception:
        user_data = {}
    student_id = user_data.get("user_id", "")
    question = request_data.get("question", "")
    homework_context = request_data.get("context", "")

    from utils.llm_client import LLMClient
    llm_client = LLMClient()

    # 构建系统提示
    system_prompt = """你是一个专业的学习辅导AI助手，擅长解答管理科学与应用相关问题。
请用简洁易懂的语言回答学生的问题，要求：
1. 回答简洁明了，直接切中要点
2. 适当举例帮助理解
3. 如果涉及计算，给出清晰的步骤
4. 最后可以给出1-2个延伸思考问题"""

    # 如果有作业上下文，加入提示
    if homework_context:
        try:
            ctx = eval(homework_context) if isinstance(homework_context, str) else homework_context
            if isinstance(ctx, dict):
                if ctx.get('report'):
                    system_prompt += f"\n\n【学生作业上下文】\n{ctx['report'][:500]}"
                if ctx.get('weak_points'):
                    system_prompt += f"\n【学生薄弱点】{', '.join(ctx['weak_points'][:5])}"
                if ctx.get('common_errors'):
                    system_prompt += f"\n【常见错误】{', '.join(ctx['common_errors'][:5])}"
        except Exception:
            if isinstance(homework_context, str) and len(homework_context) > 10:
                system_prompt += f"\n\n【上下文】{homework_context[:500]}"

    # 快速调用 Qwen 大模型直接回答
    try:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question}
        ]
        response = llm_client.chat(messages)
        if response and response.choices:
            answer = response.choices[0].message.content

            # 尝试后台异步构建学生画像提供额外建议（不影响主回答速度）
            learning_tip = ""
            if student_id and student_id != "guest":
                try:
                    profile = tutor_agent.student_profiles.get(student_id)
                    if not profile:
                        profile = tutor_agent.build_profile(student_id)
                    if profile and profile.weak_subjects and profile.weak_subjects != ["无数据"]:
                        learning_tip = f"你的薄弱学科是{'、'.join(profile.weak_subjects)}，建议重点复习相关知识点。"
                    elif profile and profile.score_trend == "下降":
                        learning_tip = "最近成绩有下降趋势，建议增加练习量并复习错题。"
                except Exception:
                    pass

            return {
                "success": True,
                "data": {
                    "answer": answer,
                    "explanation_level": "中等",
                    "related_concepts": [],
                    "follow_up_questions": [],
                    "learning_tip": learning_tip
                },
                "student_profile": None,
                "answered_at": "qwen_fast",
                "model_used": llm_client.get_model()
            }
        return {"success": False, "answer": "抱歉，AI 暂时无法回复。"}
    except Exception as e:
        print(f"AI chat error: {e}")
        return {"success": False, "answer": f"AI 服务暂时不可用，请稍后重试。"}


# --- 学生端：AI 智能出题 (QuestionGenerationAgent) ---
@app.post("/api/student/generate-questions-ai", tags=["智能体-智能出题"])
async def student_generate_questions_ai(request_data: dict, req: Request):
    """使用 QuestionGenerationAgent 基于知识点自动生成个性化练习题（调用Qwen大模型）"""
    try:
        user_data = get_current_user(req)
    except Exception:
        user_data = {"user_id": "anonymous"}

    subject = request_data.get("subject", "综合")
    knowledge_points = request_data.get("knowledge_points", "")
    difficulty = request_data.get("difficulty", "medium")
    count = request_data.get("count", 5)
    question_types = request_data.get("question_types", None)

    if not knowledge_points:
        return {"success": False, "message": "请提供知识点", "questions": []}

    try:
        result = question_gen_agent.generate(
            subject=subject,
            knowledge_points=knowledge_points,
            difficulty=difficulty,
            count=count,
            question_types=question_types
        )

        # 统一返回格式：前端期望 { success, questions: [...] }
        questions = []
        if result.get("success") and result.get("data"):
            raw_questions = result["data"].get("questions", [])
            # 转换字段名以适配前端
            for q in raw_questions:
                item = {
                    "question_type": q.get("question_type", "single"),
                    "content": q.get("content", ""),
                    "options": q.get("options", []),
                    "reference_answer": q.get("correct_answer", q.get("reference_answer", "")),
                    "explanation": q.get("explanation", ""),
                    "knowledge_point": q.get("knowledge_point", knowledge_points),
                    "difficulty": q.get("difficulty", difficulty),
                    "score": q.get("score", 10),
                }
                # 单选题标准化选项格式
                if item["question_type"] in ("single", "single_choice") and item["options"]:
                    if isinstance(item["options"], list) and len(item["options"]) > 0:
                        if isinstance(item["options"][0], str):
                            labels = ["A", "B", "C", "D", "E", "F"]
                            item["options"] = [{"label": labels[i] if i < len(labels) else str(i+1), "text": str(opt)} for i, opt in enumerate(item["options"])]
                    item["question_type"] = "single_choice"
                # 统一其他题型
                elif item["question_type"] in ("multiple", "multi_choice"):
                    item["question_type"] = "single_choice"
                elif item["question_type"] in ("fill", "calculation", "essay"):
                    item["question_type"] = "short_answer"

                questions.append(item)

        return {
            "success": True,
            "questions": questions,
            "model_used": result.get("model_used", "qwen"),
            "generated_at": result.get("generated_at", "question_generation_agent"),
            "rag_references": result.get("rag_references", 0)
        }
    except Exception as e:
        print(f"[generate-questions-ai] Error: {e}")
        return {"success": False, "message": f"AI出题失败: {str(e)}", "questions": []}


@app.post("/api/student/generate-personalized-questions", tags=["智能体-智能出题"])
async def student_generate_personalized_questions(request_data: dict, req: Request):
    """基于学生错题历史生成个性化变式题"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    knowledge_points = request_data.get("knowledge_points", "")

    wrong_history = data_store.get_wrong_book_items(student_id)

    result = question_gen_agent.generate_personalized(
        subject=request_data.get("subject", "数学"),
        knowledge_points=knowledge_points,
        wrong_history=wrong_history[:10],
        count=request_data.get("count", 3)
    )
    return result


# --- 学生端：错题再练习 (RetryAgent) ---
@app.get("/api/student/retry-plan", tags=["智能体-错题练习"])
async def student_retry_plan(req: Request, plan_type: str = "daily", max_questions: int = 5):
    """使用 RetryAgent 生成错题再练习计划"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")

    result = retry_agent.generate_retry_plan(
        student_id=student_id,
        plan_type=plan_type,
        max_questions=max_questions
    )
    return result


@app.post("/api/student/retry-similar", tags=["智能体-错题练习"])
async def student_retry_similar(request_data: dict, req: Request):
    """为单道错题生成变式题"""
    get_current_user(req)
    wrong_item = request_data.get("wrong_item", {})
    if not wrong_item:
        return {"success": False, "message": "请提供错题信息"}

    result = retry_agent.generate_similar(wrong_item)
    return result


@app.post("/api/student/check-answer", tags=["智能体-错题练习"])
async def student_check_answer(request_data: dict, req: Request):
    """评估学生再练习的答案是否正确"""
    get_current_user(req)
    question_content = request_data.get("question", "")
    student_answer = request_data.get("student_answer", "")
    correct_answer = request_data.get("correct_answer", "")
    question_type = request_data.get("question_type", "essay")

    if not question_content or not student_answer:
        return {"success": False, "message": "题目内容和答案不能为空"}

    # 客观题（选择题）直接比较
    if question_type in ("single", "multiple"):
        is_correct = student_answer.strip().upper() == correct_answer.strip().upper()
        return {
            "success": True,
            "data": {
                "is_correct": is_correct,
                "correct_answer": correct_answer,
                "feedback": "回答正确！" if is_correct else f"回答错误。正确答案是：{correct_answer}"
            }
        }

    # 主观题用 LLM 评估
    try:
        from utils.llm_client import LLMClient
        llm = LLMClient()
        messages = [
            {"role": "system", "content": "你是一个严格的阅卷老师。请判断学生的答案是否正确，并给出简短评语。"},
            {"role": "user", "content": f"""题目：{question_content}
标准答案：{correct_answer}
学生答案：{student_answer}

请判断学生答案是否正确，按以下格式输出：
---CORRECT---
true 或 false
---FEEDBACK---
（简短的评语，指出对错原因）"""}
        ]
        response = llm.chat(messages, model=os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max'))
        result_text = response.choices[0].message.content

        is_correct = "true" in result_text.split("---CORRECT---")[1].split("---")[0].strip().lower() if "---CORRECT---" in result_text else False
        feedback = ""
        if "---FEEDBACK---" in result_text:
            feedback = result_text.split("---FEEDBACK---")[1].strip()

        return {
            "success": True,
            "data": {
                "is_correct": is_correct,
                "correct_answer": correct_answer,
                "feedback": feedback or ("回答正确！" if is_correct else f"回答错误。正确答案是：{correct_answer}")
            }
        }
    except Exception as e:
        return {
            "success": True,
            "data": {
                "is_correct": False,
                "correct_answer": correct_answer,
                "feedback": f"评估异常：{str(e)}，正确答案参考：{correct_answer}"
            }
        }


@app.get("/api/student/retry-stats", tags=["智能体-错题练习"])
async def student_retry_stats(req: Request):
    """获取错题复习统计"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    result = retry_agent.retry_statistics(student_id)
    return result


@app.post("/api/student/adaptive-test", tags=["智能体-错题练习"])
async def student_adaptive_test(request_data: dict, req: Request):
    """自适应测试：根据上次答题结果调整难度"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    current_difficulty = request_data.get("current_difficulty", "medium")
    last_correct = request_data.get("last_correct", None)

    result = retry_agent.adaptive_test(
        student_id=student_id,
        current_difficulty=current_difficulty,
        last_correct=last_correct
    )
    return result


# --- 学生端：学习画像 (StudentProfileAgent) ---
@app.get("/api/student/profile", tags=["智能体-学习画像"])
async def student_profile(req: Request):
    """使用 StudentProfileAgent 获取学生综合学习画像"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    result = profile_agent.build_profile(student_id)
    return result


@app.get("/api/student/learning-advice", tags=["智能体-学习画像"])
async def student_learning_advice(req: Request):
    """获取个性化学习建议"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    result = tutor_agent.get_learning_advice(student_id)
    return result


# --- 教师端：学生画像 (StudentProfileAgent) ---
@app.get("/api/teacher/profiles/class/{class_name}", tags=["智能体-学习画像"])
async def teacher_class_profiles(class_name: str, req: Request):
    """获取全班学生画像汇总"""
    get_current_user(req)
    result = profile_agent.get_class_profiles(class_name)
    return result


# --- 难度评估 (DifficultyAgent) ---
@app.post("/api/grading/difficulty-assessment", tags=["智能体-难度评估"])
async def grading_difficulty_assessment(request_data: dict, req: Request):
    """使用 DifficultyAgent 评估题目难度并计算权重"""
    get_current_user(req)
    questions = request_data.get("questions", [])
    student_id = request_data.get("student_id", None)

    result = difficulty_agent.assess(questions, student_id)
    return result


@app.post("/api/grading/weighted-score", tags=["智能体-难度评估"])
async def grading_weighted_score(request_data: dict, req: Request):
    """计算加权得分（基于难度评估）"""
    get_current_user(req)
    questions = request_data.get("questions", [])
    earned_scores = request_data.get("earned_scores", {})
    student_id = request_data.get("student_id", None)

    result = difficulty_agent.calculate_weighted_score(
        questions, earned_scores, student_id
    )
    return result


# --- 学生端：个人预警 (EarlyWarningAgent) ---
@app.get("/api/student/early-warning", tags=["智能体-学习预警"])
async def student_early_warning(req: Request):
    """学生查看自己的学习预警"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    result = early_warning_agent.check_student(student_id)
    return result


# ==================== 教师端-学生端互通 API ====================

@app.put("/api/student/wrong-book/{item_id}/status", tags=["错题本互通"])
async def update_wrong_book_status(item_id: str, request_data: dict, req: Request):
    """更新错题复习状态（学生端操作）"""
    get_current_user(req)
    status = request_data.get("status", "reviewed")
    success = data_store.update_wrong_book_status(item_id, status)
    if not success:
        raise HTTPException(status_code=404, detail="错题记录不存在")
    return {"success": True, "message": "状态已更新"}


@app.post("/api/student/collections", tags=["收藏互通"])
async def add_collection(request_data: dict, req: Request):
    """添加知识点收藏"""
    user_data = get_current_user(req)
    point_id = request_data.get("point_id", "")
    knowledge_point = request_data.get("knowledge_point", "")
    source_homework = request_data.get("source_homework", "")
    source_score = request_data.get("source_score", 0)
    
    result = data_store.add_collection(
        student_id=user_data["user_id"],
        point_id=point_id,
        knowledge_point=knowledge_point,
        source_homework=source_homework,
        source_score=source_score
    )
    return {"success": True, "collection_id": result.collection_id}


@app.put("/api/student/collections/{collection_id}/status", tags=["收藏互通"])
async def update_collection_status(collection_id: str, request_data: dict, req: Request):
    """更新收藏掌握状态"""
    get_current_user(req)
    status = request_data.get("status", "mastered")
    success = data_store.update_collection_status(collection_id, status)
    if not success:
        raise HTTPException(status_code=404, detail="收藏记录不存在")
    return {"success": True}


@app.post("/api/student/collections/{collection_id}/view", tags=["收藏互通"])
async def increment_collection_view(collection_id: str, req: Request):
    """增加收藏查看次数"""
    get_current_user(req)
    data_store.increment_collection_view(collection_id)
    return {"success": True}


@app.get("/api/student/knowledge-docs", tags=["知识文档互通"])
async def student_knowledge_docs(req: Request):
    """学生端查看教师上传的知识文档"""
    get_current_user(req)
    docs = data_store.get_knowledge_docs()
    return {"success": True, "data": docs}


@app.get("/api/student/homework/{homework_id}/standard", tags=["标准答案互通"])
async def student_get_standard_answer(homework_id: str, req: Request):
    """学生查看教师上传的标准答案"""
    get_current_user(req)
    std = data_store.get_standard_answer(homework_id)
    if not std:
        return {"success": False, "message": "教师尚未上传标准答案"}
    return {"success": True, "data": std}


@app.post("/api/teacher/standard-answer/upload", tags=["标准答案互通"])
async def teacher_upload_standard(request: Request):
    """教师上传标准答案文件"""
    user_data = get_current_user(request)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限")
    try:
        form = await request.form()
        homework_id = form.get("homework_id", "")
        file = form.get("file")
        if not file or not homework_id:
            return {"success": False, "message": "缺少作业ID或文件"}
        
        upload_dir = ensure_dir("data/standards")
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, file.filename)
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        file_type = file.filename.rsplit(".", 1)[-1].upper() if "." in file.filename else "UNKNOWN"
        std = data_store.add_standard_answer(
            homework_id=homework_id,
            file_path=file_path,
            file_type=file_type
        )
        return {"success": True, "standard_id": std.standard_id}
    except Exception as e:
        return {"success": False, "message": str(e)}


@app.post("/api/teacher/standard-answer/upload-and-grade", tags=["标准答案互通"])
async def teacher_upload_standard_and_grade(request: Request):
    """教师上传标准答案后自动触发批量批改"""
    user_data = get_current_user(request)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限")
    try:
        form = await request.form()
        homework_id = form.get("homework_id", "")
        file = form.get("file")
        if not file or not homework_id:
            return {"success": False, "message": "缺少作业ID或文件"}
        
        upload_dir = ensure_dir("data/standards")
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, file.filename)
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        file_type = file.filename.rsplit(".", 1)[-1].upper() if "." in file.filename else "UNKNOWN"
        data_store.add_standard_answer(
            homework_id=homework_id,
            file_path=file_path,
            file_type=file_type
        )
        
        # 自动触发批量批改
        grade_result = auto_grading_agent.batch_grade(homework_id)
        return {
            "success": True,
            "message": "标准答案已上传，自动批改已完成",
            "grade_result": grade_result
        }
    except Exception as e:
        return {"success": False, "message": str(e)}


# ==================== 数据导出 API (D-5) ====================

@app.get("/api/export/grades", tags=["数据导出"])
async def export_grades(req: Request, format: str = "json"):
    """导出成绩数据"""
    user_data = get_current_user(req)
    if user_data.get("role") == "teacher":
        submissions = []
        for sub in data_store.submissions.values():
            if sub.status == "graded":
                hw = data_store.homeworks.get(sub.homework_id)
                student = data_store.users.get(sub.student_id)
                submissions.append({
                    "submission_id": sub.submission_id,
                    "homework_title": hw.title if hw else "",
                    "subject": hw.subject if hw else "",
                    "student_name": student.username if student else "",
                    "class_name": student.class_name if student else "",
                    "score": sub.score,
                    "max_score": hw.max_score if hw else 100,
                    "submission_time": sub.submission_time,
                    "feedback": sub.feedback
                })
        return {"success": True, "data": submissions, "count": len(submissions)}
    else:
        submissions = data_store.get_student_submissions(user_data["user_id"])
        return {"success": True, "data": submissions, "count": len(submissions)}


@app.get("/api/export/wrong-book", tags=["数据导出"])
async def export_wrong_book(req: Request):
    """导出错题本数据"""
    user_data = get_current_user(req)
    student_id = user_data.get("user_id", "")
    items = data_store.get_wrong_book_items(student_id)
    return {"success": True, "data": items, "count": len(items)}


# ==================== 教师端预警汇总 API (D-12) ====================

@app.get("/api/teacher/warning-summary", tags=["学习预警互通"])
async def teacher_warning_summary(req: Request):
    """教师仪表盘获取预警汇总（跨班级）"""
    user_data = get_current_user(req)
    if user_data.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="无权限")
    
    teacher_id = user_data["user_id"]
    homeworks = data_store.get_all_homeworks(teacher_id)
    
    # 收集所有班级和学生提交
    all_submissions = []
    seen_students = set()
    for hw in homeworks:
        subs = data_store.get_submissions_by_homework(hw["homework_id"])
        for sub in subs:
            sid = sub.get("student_id", "")
            if sid not in seen_students:
                seen_students.add(sid)
            all_submissions.append(sub)
    
    # 预警指标
    total_students = len(seen_students)
    low_score_students = []
    overdue_count = 0
    
    for hw in homeworks:
        subs = data_store.get_submissions_by_homework(hw["homework_id"])
        student_subs = {}
        for sub in subs:
            sid = sub.get("student_id", "")
            student_subs[sid] = sub
        
        for sid in seen_students:
            if sid not in student_subs and hw["deadline"] < datetime.now().strftime("%Y-%m-%d"):
                overdue_count += 1
    
    for sub in all_submissions:
        if sub.get("status") == "graded":
            max_s = sub.get("max_score", 100)
            score = sub.get("score", 0)
            if max_s > 0 and (score / max_s) < 0.6:
                student_name = sub.get("student_name", "")
                low_score_students.append({
                    "student_name": student_name,
                    "score": score,
                    "max_score": max_s,
                    "homework_title": sub.get("homework_title", "")
                })
    
    return {
        "success": True,
        "data": {
            "total_students": total_students,
            "low_score_count": len(low_score_students),
            "low_score_students": low_score_students[:5],
            "overdue_count": overdue_count,
            "pending_review": sum(1 for sub in all_submissions if sub.get("status") == "submitted")
        }
    }


# ==================== 学生端作业按班级过滤 ====================

@app.get("/api/student/class-homeworks", tags=["作业班级互通"])
async def student_class_homeworks(req: Request):
    """学生按班级获取作业列表（只看到同班教师发布的作业）+ 提交状态"""
    user_data = get_current_user(req)
    student_class = user_data.get("class_name", "")
    student_id = user_data.get("user_id", "")
    
    all_homeworks = data_store.get_all_homeworks()
    if not student_class:
        filtered = all_homeworks
    else:
        # 过滤：作业无班级限制（class_id为空）或匹配学生班级
        filtered = []
        for hw in all_homeworks:
            hw_class_id = hw.get("class_id", "")
            if not hw_class_id or hw_class_id == student_class:
                created_by = hw.get("created_by", "")
                teacher = data_store.users.get(created_by) if isinstance(created_by, str) else None
                if not teacher or teacher.class_name == student_class:
                    filtered.append(hw)
                elif not hw_class_id:
                    filtered.append(hw)
    
    # 附加学生提交状态
    submissions = data_store.get_student_submissions(student_id)
    submitted_hw_ids = {}
    for sub in submissions:
        submitted_hw_ids[sub["homework_id"]] = sub
    
    for hw in filtered:
        sub = submitted_hw_ids.get(hw["homework_id"])
        if sub:
            hw["my_status"] = sub["status"]
            hw["my_score"] = sub.get("score", 0)
            hw["my_submission_id"] = sub.get("submission_id", "")
        else:
            hw["my_status"] = "pending"
            hw["my_score"] = 0
            hw["my_submission_id"] = ""
    
    return {"success": True, "data": filtered}


# ==================== RAG 知识库 API（science_datebase 数据驱动） ====================

@app.get("/api/rag/categories", tags=["RAG知识库"])
async def rag_categories(req: Request):
    """获取 science_datebase 知识库的学科分类树"""
    get_current_user(req)
    try:
        categories = rag_retriever.get_categories()
        return categories
    except Exception as e:
        return {"success": False, "message": str(e), "data": {"categories": [], "total_documents": 0}}


@app.get("/api/rag/knowledge-list", tags=["RAG知识库"])
async def rag_knowledge_list(
    req: Request,
    category: str = None,
    subcategory: str = None,
    keyword: str = None,
    page: int = 1,
    page_size: int = 20
):
    """获取知识文档列表（分页+筛选），数据来源 science_datebase"""
    get_current_user(req)
    try:
        result = rag_retriever.get_knowledge_list(
            category=category,
            subcategory=subcategory,
            keyword=keyword,
            page=page,
            page_size=page_size
        )
        return result
    except Exception as e:
        return {"success": False, "message": str(e), "data": {"items": [], "total": 0}}


@app.get("/api/rag/knowledge-detail/{doc_id}", tags=["RAG知识库"])
async def rag_knowledge_detail(doc_id: str, req: Request):
    """获取单个知识文档的完整内容"""
    get_current_user(req)
    try:
        detail = rag_retriever.get_knowledge_detail(doc_id)
        if detail:
            return detail
        return {"success": False, "message": "文档不存在"}
    except Exception as e:
        return {"success": False, "message": str(e)}


@app.post("/api/rag/search", tags=["RAG知识库"])
async def rag_search(req: Request):
    """RAG 搜索：FAISS 语义搜索 + 关键词匹配"""
    get_current_user(req)
    try:
        body = await req.json()
        query = body.get('query', '')
        top_k = body.get('top_k', 5)
        use_faiss = body.get('use_faiss', True)
        
        if not query or len(query.strip()) < 2:
            return {"success": False, "message": "搜索关键词至少2个字符"}
        
        result = rag_retriever.search_enhanced(query, top_k=top_k, use_faiss=use_faiss)
        return result
    except Exception as e:
        return {"success": False, "message": str(e)}


@app.post("/api/rag/knowledge", tags=["RAG知识库"])
async def rag_enhanced_knowledge(req: Request):
    """
    增强知识检索：RAG 检索 + LLM 生成结构化知识讲解
    返回详细的解释、公式、示例和参考资料
    """
    get_current_user(req)
    try:
        body = await req.json()
        subject = body.get('subject', '管理科学与应用')
        topics = body.get('topics', [])
        
        if not topics:
            return {"success": False, "message": "请提供检索主题列表"}
        
        result = retrieval_agent.retrieve(subject, topics)
        return result
    except Exception as e:
        return {"success": False, "message": str(e), "data": {"knowledge_points": []}}


@app.get("/api/rag/knowledge/stats", tags=["RAG知识库"])
async def rag_knowledge_stats(req: Request):
    """获取知识库统计信息"""
    get_current_user(req)
    try:
        if not rag_retriever.documents_meta:
            rag_retriever.documents_meta = rag_retriever._load_documents_with_metadata()
        
        categories = {}
        for doc in rag_retriever.documents_meta:
            cat = doc['category']
            if cat not in categories:
                categories[cat] = 0
            categories[cat] += 1
        
        index_stats = {"total": 0, "status": "inactive"}
        if rag_retriever.index and rag_retriever.index.ntotal > 0:
            index_stats = {
                "total": int(rag_retriever.index.ntotal),
                "dimension": int(rag_retriever.index.d),
                "status": "active"
            }
        
        return {
            "success": True,
            "data": {
                "total_documents": len(rag_retriever.documents_meta),
                "total_documents_indexed": index_stats["total"],
                "index_status": index_stats["status"],
                "category_breakdown": categories
            }
        }
    except Exception as e:
        return {"success": False, "message": str(e)}


# ==================== 文件下载 API（教师端↔学生端互通） ====================

@app.get("/api/download/knowledge/{doc_id}", tags=["文件下载互通"])
async def download_knowledge_doc(doc_id: str, req: Request):
    """下载教师上传的知识文档（学生端/教师端通用）"""
    user_data = get_current_user(req)
    user_id = user_data.get("user_id", "")
    if not user_id or user_id == "guest":
        raise HTTPException(status_code=403, detail="请先登录")
    
    doc = data_store.knowledge_docs.get(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    
    file_path = doc.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件已被删除")
    
    # 检测 MIME 类型
    content_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    file_name = doc.file_name.encode("utf-8").decode("latin-1")
    
    return FileResponse(
        file_path,
        media_type=content_type,
        filename=doc.file_name,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{doc.file_name}"}
    )


@app.get("/api/download/standard/{standard_id}", tags=["文件下载互通"])
async def download_standard_answer(standard_id: str, req: Request):
    """下载教师上传的标准答案文件（学生端查看标准答案时使用）"""
    user_data = get_current_user(req)
    user_id = user_data.get("user_id", "")
    if not user_id or user_id == "guest":
        raise HTTPException(status_code=403, detail="请先登录")
    
    std = data_store.standards.get(standard_id)
    if not std:
        raise HTTPException(status_code=404, detail="标准答案不存在")
    
    file_path = std.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件已被删除")
    
    content_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    
    return FileResponse(
        file_path,
        media_type=content_type,
        filename=std.file_path.split("/")[-1] if "/" in std.file_path else std.file_path.split("\\")[-1],
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{std.file_path.split('/')[-1] if '/' in std.file_path else std.file_path.split(chr(92))[-1]}"}
    )


# ==================== 学生端文件提交作业 API ====================

def _extract_text_from_file(file_path: str, file_type: str) -> str:
    """
    本地提取文件中的文本内容（不依赖外部 API）
    支持：PDF(文本型)、DOCX、TXT、Markdown
    
    返回提取的文本内容，失败返回空字符串
    """
    text = ""
    ext = file_type.lower()
    
    # 方式1：TXT/Markdown 直接读取
    if ext in ['txt', 'md', 'markdown', 'csv', 'json']:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            print(f"[file-extract] TXT 直接读取: {len(text)} 字符")
            return text
        except UnicodeDecodeError:
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    text = f.read()
                print(f"[file-extract] TXT GBK 读取: {len(text)} 字符")
                return text
            except Exception:
                pass
    
    # 方式2：DOCX 用 python-docx 提取
    if ext in ['docx', 'doc']:
        try:
            from docx import Document
            doc = Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            # 也提取表格
            for table in doc.tables:
                for row in table.rows:
                    row_text = ' | '.join(cell.text for cell in row.cells if cell.text.strip())
                    if row_text:
                        paragraphs.append(row_text)
            text = '\n'.join(paragraphs)
            print(f"[file-extract] DOCX 提取: {len(text)} 字符")
            return text
        except Exception as e:
            print(f"[file-extract] DOCX 提取失败: {e}")
    
    # 方式3：PDF 用 PyPDF2 提取
    if ext == 'pdf':
        try:
            import PyPDF2
            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                pages = []
                for i, page in enumerate(reader.pages):
                    page_text = page.extract_text()
                    if page_text and page_text.strip():
                        pages.append(f"--- 第{i+1}页 ---\n{page_text.strip()}")
                text = '\n\n'.join(pages)
            print(f"[file-extract] PDF(PyPDF2) 提取: {len(text)} 字符, {len(pages)} 页")
            return text
        except Exception as e:
            print(f"[file-extract] PDF 提取失败: {e}")
    
    return text


@app.post("/api/student/submit-file", tags=["学生端文件提交"])
async def student_submit_file(
    request: Request,
    homework_id: str = Form(...),
    file: UploadFile = File(...)
):
    """学生以文件形式提交作业（PDF/DOCX/TXT/图片）— 自动提取文件内容"""
    user_data = get_current_user(request)
    if user_data.get("role") != "student":
        raise HTTPException(status_code=403, detail="仅学生可提交作业")
    
    student_id = user_data.get("user_id", "")
    if not student_id or student_id == "guest":
        raise HTTPException(status_code=403, detail="请先登录")
    
    # 验证作业存在
    hw_detail = data_store.get_homework_detail(homework_id)
    if not hw_detail:
        raise HTTPException(status_code=404, detail="作业不存在")
    
    # 创建上传目录
    upload_dir = ensure_dir("data", "submissions", homework_id)
    os.makedirs(upload_dir, exist_ok=True)
    
    # 保存文件（加时间戳防重名）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_filename = f"{student_id}_{timestamp}_{file.filename}"
    file_path = os.path.join(upload_dir, safe_filename)
    
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    
    file_type = file.filename.rsplit(".", 1)[-1].upper() if "." in file.filename else "UNKNOWN"
    
    # ===== 步骤1：优先本地提取文本（文本类文件不需要 OCR） =====
    extracted_text = _extract_text_from_file(file_path, file_type)
    
    # ===== 步骤2：本地提取为空时，尝试 PaddleOCR（图片/扫描件） =====
    ocr_result_text = ""
    ocr_parsed = False
    extraction_source = ""
    
    if extracted_text and len(extracted_text.strip()) >= 10:
        # 本地提取成功
        ocr_result_text = extracted_text
        ocr_parsed = True
        extraction_source = f"local_{file_type.lower()}"
        print(f"[submit-file] 本地文本提取成功: {len(ocr_result_text)} 字符, 来源={extraction_source}")
    else:
        # 本地提取失败或内容太少，尝试 OCR
        print(f"[submit-file] 本地提取为空或内容过少({len(extracted_text)}字符)，尝试 OCR...")
        try:
            ocr_result = ocr_agent.recognize_file(file_path)
            if ocr_result.get("success") and ocr_result.get("text"):
                ocr_result_text = ocr_result["text"]
                ocr_parsed = True
                extraction_source = ocr_result.get("source", "ocr")
                print(f"[submit-file] OCR 解析成功: {len(ocr_result_text)} 字符, source={extraction_source}")
            else:
                print(f"[submit-file] OCR 解析失败: {ocr_result.get('error', '未知错误')}")
        except Exception as e:
            print(f"[submit-file] OCR 解析异常: {e}")
    
    # 限制内容长度
    content_for_storage = ocr_result_text[:10000] if ocr_result_text else ""
    
    # ===== 步骤3：创建提交记录（含文件路径 + 提取文本） =====
    submission = data_store.add_submission(
        homework_id=homework_id,
        student_id=student_id,
        answers=[{
            "type": "file",
            "file_path": file_path,
            "file_type": file_type,
            "original_name": file.filename,
            "ocr_text": content_for_storage,
            "ocr_parsed": ocr_parsed,
            "extraction_source": extraction_source
        }],
        file_path=file_path,
        file_type=file_type
    )
    
    # ===== 步骤4：将提取的文本写入 submission.content 供批改使用 =====
    if ocr_parsed and content_for_storage:
        try:
            data_store.update_submission_content(submission.submission_id, content_for_storage)
            print(f"[submit-file] 内容已写入 submission.content: {len(content_for_storage)} 字符")
        except Exception as e:
            print(f"[submit-file] 更新 submission content 失败: {e}")
    
    return {
        "success": True,
        "message": "文件提交成功" + ("（已自动提取内容）" if ocr_parsed else "（未识别到文字内容）"),
        "submission_id": submission.submission_id,
        "ocr_parsed": ocr_parsed,
        "text_length": len(content_for_storage),
        "extraction_source": extraction_source,
        "ocr_text_preview": ocr_result_text[:200] if ocr_result_text else ""
    }


@app.post("/api/student/submit-file-agent", tags=["学生端"])
async def student_submit_file_agent(
    request: Request,
    homework_id: str = Form(...),
    file: UploadFile = File(...)
):
    """
    学生通过文件提交作业 — 使用 FileParser Agent 智能解析文档
    适用于：PDF / DOCX / TXT 等文本类文档
    支持本地文本提取 + OCR 增强解析
    """
    user_data = get_current_user(request)
    if user_data.get("role") != "student":
        raise HTTPException(status_code=403, detail="仅学生可提交作业")
    
    student_id = user_data.get("user_id", "")
    if not student_id or student_id == "guest":
        raise HTTPException(status_code=403, detail="请先登录")
    
    hw_detail = data_store.get_homework_detail(homework_id)
    if not hw_detail:
        raise HTTPException(status_code=404, detail="作业不存在")
    
    upload_dir = ensure_dir("data", "submissions", homework_id)
    os.makedirs(upload_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_filename = f"{student_id}_{timestamp}_{file.filename}"
    file_path = os.path.join(upload_dir, safe_filename)
    
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    
    file_type = file.filename.rsplit(".", 1)[-1].upper() if "." in file.filename else "UNKNOWN"
    
    # ===== 使用 Agent 智能解析文档内容 =====
    parsed_text = ""
    extraction_source = ""
    
    # 优先本地提取
    extracted_text = _extract_text_from_file(file_path, file_type)
    if extracted_text and len(extracted_text.strip()) >= 10:
        parsed_text = extracted_text
        extraction_source = f"local_{file_type.lower()}"
    else:
        # 本地提取失败 → 尝试 OCR 增强
        try:
            ocr_result = ocr_agent.recognize_file(file_path)
            if ocr_result.get("success") and ocr_result.get("text"):
                parsed_text = ocr_result["text"]
                extraction_source = ocr_result.get("source", "ocr_agent")
        except Exception as e:
            print(f"[submit-file-agent] Agent 解析异常: {e}")
    
    content_for_storage = parsed_text[:10000] if parsed_text else ""
    
    submission = data_store.add_submission(
        homework_id=homework_id,
        student_id=student_id,
        answers=[{
            "type": "file_agent",
            "file_path": file_path,
            "file_type": file_type,
            "original_name": file.filename,
            "ocr_text": content_for_storage,
            "parsed": bool(parsed_text),
            "extraction_source": extraction_source
        }],
        file_path=file_path,
        file_type=file_type
    )
    
    if content_for_storage:
        try:
            data_store.update_submission_content(submission.submission_id, content_for_storage)
        except Exception as e:
            print(f"[submit-file-agent] 更新内容失败: {e}")
    
    return {
        "success": True,
        "message": "文件提交成功，AI已自动解析文档内容" if parsed_text else "文件提交成功",
        "submission_id": submission.submission_id,
        "parsed": bool(parsed_text),
        "text_length": len(content_for_storage)
    }


@app.post("/api/student/submit-image", tags=["学生端"])
async def student_submit_image(
    request: Request,
    homework_id: str = Form(...),
    file: UploadFile = File(...)
):
    """
    学生通过图片提交作业 — 使用 OCRAgent 识别图片中的文字
    适用于：JPG / PNG / BMP / WEBP 等图片格式
    """
    user_data = get_current_user(request)
    if user_data.get("role") != "student":
        raise HTTPException(status_code=403, detail="仅学生可提交作业")
    
    student_id = user_data.get("user_id", "")
    if not student_id or student_id == "guest":
        raise HTTPException(status_code=403, detail="请先登录")
    
    hw_detail = data_store.get_homework_detail(homework_id)
    if not hw_detail:
        raise HTTPException(status_code=404, detail="作业不存在")
    
    # 验证图片格式
    allowed_image_types = ['jpg', 'jpeg', 'png', 'bmp', 'webp', 'heic', 'gif']
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed_image_types:
        raise HTTPException(status_code=400, detail=f"不支持的图片格式: {ext}")
    
    upload_dir = ensure_dir("data", "submissions", homework_id)
    os.makedirs(upload_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_filename = f"{student_id}_{timestamp}_{file.filename}"
    file_path = os.path.join(upload_dir, safe_filename)
    
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    
    file_type = ext.upper()
    
    # ===== 使用 OCRAgent 识别图片文字 =====
    ocr_text = ""
    ocr_success = False
    extraction_source = ""
    
    try:
        ocr_result = ocr_agent.recognize_file(file_path)
        if ocr_result.get("success") and ocr_result.get("text"):
            ocr_text = ocr_result["text"]
            ocr_success = True
            extraction_source = ocr_result.get("source", "paddle_ocr")
            print(f"[submit-image] OCR 识别成功: {len(ocr_text)} 字符")
        else:
            print(f"[submit-image] OCR 识别失败: {ocr_result.get('error', '未知错误')}")
    except Exception as e:
        print(f"[submit-image] OCR 识别异常: {e}")
    
    if not ocr_text:
        ocr_text = f"[图片提交] {file.filename} (未识别到文字)"
    
    content_for_storage = ocr_text[:10000] if ocr_success else ""
    
    submission = data_store.add_submission(
        homework_id=homework_id,
        student_id=student_id,
        answers=[{
            "type": "image",
            "file_path": file_path,
            "file_type": file_type,
            "original_name": file.filename,
            "ocr_text": content_for_storage,
            "ocr_success": ocr_success,
            "extraction_source": extraction_source
        }],
        file_path=file_path,
        file_type=file_type
    )
    
    if content_for_storage:
        try:
            data_store.update_submission_content(submission.submission_id, content_for_storage)
        except Exception as e:
            print(f"[submit-image] 更新内容失败: {e}")
    
    return {
        "success": True,
        "message": "图片提交成功，OCR文字识别已完成" if ocr_success else "图片提交成功",
        "submission_id": submission.submission_id,
        "ocr_success": ocr_success,
        "text_length": len(content_for_storage),
        "ocr_text_preview": ocr_text[:200] if ocr_success else ""
    }


# ==================== 向量化进度推送 API (D-13) ====================

@app.get("/api/teacher/vectorization-progress/{doc_id}", tags=["智能体-向量化"])
async def teacher_vectorization_progress(doc_id: str, req: Request):
    """获取文档向量化的实时进度（前端轮询）"""
    get_current_user(req)
    
    doc = data_store.knowledge_docs.get(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    
    # 从 VectorizationAgent 获取进度（如果支持）
    progress_info = vectorization_agent.get_progress(doc_id) if hasattr(vectorization_agent, 'get_progress') else None
    
    return {
        "success": True,
        "data": {
            "doc_id": doc_id,
            "title": doc.title,
            "vector_status": doc.vector_status,
            "vectorized": doc.vectorized,
            "progress": progress_info.get("progress", 0) if progress_info else (100 if doc.vectorized else 0),
            "message": progress_info.get("message", "向量化已就绪" if doc.vectorized else "等待处理") if progress_info else ("向量化已就绪" if doc.vectorized else "等待处理")
        }
    }


# ==================== 错题本：千问大模型代理 API（前端直接调用） ====================

@app.post("/api/llm/generate-question", tags=["千问大模型代理"])
async def llm_generate_question(request_data: dict, req: Request):
    """前端直接调用千问大模型生成变式题（绕过 RetryAgent）"""
    get_current_user(req)
    prompt = request_data.get("prompt", "")
    subject = request_data.get("subject", "管理学")
    knowledge = request_data.get("knowledge", "")

    if not prompt:
        return {"success": False, "message": "请提供提示词"}

    try:
        from utils.llm_client import LLMClient
        llm = LLMClient()
        messages = [
            {"role": "system", "content": f"你是一个{subject}学科的资深出题专家。请严格按照要求的 JSON 格式输出，不要包含任何其他内容。"},
            {"role": "user", "content": prompt}
        ]
        response = llm.chat(messages, model=os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max'))
        result_text = response.choices[0].message.content.strip()

        # 尝试提取 JSON（可能被 markdown 代码块包裹）
        if "```json" in result_text:
            json_str = result_text.split("```json")[1].split("```")[0].strip()
        elif "```" in result_text:
            json_str = result_text.split("```")[1].split("```")[0].strip()
        else:
            json_str = result_text

        parsed = json.loads(json_str)
        return {"success": True, "data": parsed}
    except json.JSONDecodeError as e:
        return {
            "success": True,
            "data": {
                "content": result_text if 'result_text' in dir() else prompt[:100],
                "options": [],
                "correct_answer": "请参考教材相关章节",
                "hint": "回顾相关知识点",
                "question_type": "essay",
                "explanation": "本题考察" + knowledge + "相关知识点"
            }
        }
    except Exception as e:
        return {"success": False, "message": f"千问出题失败: {str(e)}"}


@app.post("/api/llm/evaluate-answer", tags=["千问大模型代理"])
async def llm_evaluate_answer(request_data: dict, req: Request):
    """前端直接调用千问大模型评估学生答案"""
    get_current_user(req)
    prompt = request_data.get("prompt", "")

    if not prompt:
        return {"success": False, "message": "请提供评估提示词"}

    try:
        from utils.llm_client import LLMClient
        llm = LLMClient()
        messages = [
            {"role": "system", "content": "你是一个严格的阅卷老师。请严格按照要求的 JSON 格式输出，不要包含任何其他内容。"},
            {"role": "user", "content": prompt}
        ]
        response = llm.chat(messages, model=os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max'))
        result_text = response.choices[0].message.content.strip()

        # 尝试提取 JSON
        if "```json" in result_text:
            json_str = result_text.split("```json")[1].split("```")[0].strip()
        elif "```" in result_text:
            json_str = result_text.split("```")[1].split("```")[0].strip()
        else:
            json_str = result_text

        parsed = json.loads(json_str)
        return {"success": True, "data": parsed}
    except json.JSONDecodeError:
        # 降级：从文本中提取关键信息
        is_correct = "正确" in result_text[:50] or "true" in result_text[:50].lower()
        return {
            "success": True,
            "data": {
                "is_correct": is_correct,
                "feedback": result_text[:500] if 'result_text' in dir() else "评估完成",
                "correct_answer": "",
                "explanation": ""
            }
        }
    except Exception as e:
        return {"success": False, "message": f"千问评估失败: {str(e)}"}


@app.post("/api/llm/review-answer", tags=["千问大模型代理"])
async def llm_review_answer(request_data: dict, req: Request):
    """AI复查：使用千问大模型重新审阅学生答案，给出专业复查意见"""
    get_current_user(req)
    prompt = request_data.get("prompt", "")

    if not prompt:
        return {"success": False, "message": "请提供复查提示词"}

    try:
        from utils.llm_client import LLMClient
        llm = LLMClient()
        messages = [
            {"role": "system", "content": "你是一位经验丰富的资深阅卷教授，负责对已批改的作业进行AI复查。请仔细审阅题目、学生答案和参考答案，给出专业、详细的复查意见。请用中文回复，保持客观公正的语气。"},
            {"role": "user", "content": prompt}
        ]
        response = llm.chat(messages, model=os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max'))
        result_text = response.choices[0].message.content.strip()
        return {"success": True, "data": {"review": result_text}}
    except Exception as e:
        return {"success": False, "message": f"千问复查失败: {str(e)}"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)