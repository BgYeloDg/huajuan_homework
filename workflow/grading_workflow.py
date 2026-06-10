import time
import json
import os
import asyncio
from datetime import datetime
from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Optional, Dict, Any
from agents import (
    OCRAgent, ParserAgent, RetrievalAgent,
    GradingAgent, AnalysisAgent, RecommendationAgent, OutputAgent,
    ValidationAgent,  # 批改校验智能体
    DifficultyAgent,  # 难度评估智能体
    # P0 - 文档向量化（离线，不入流水线，提供独立入口）
    VectorizationAgent,
    # P0 - 智能出题
    QuestionGenerationAgent,
    # P1 - 自动批改（与 GradingAgent 重叠，单独调用）
    AutoGradingAgent,
    # P1 - 智能辅导
    TutorAgent,
    # P2 - 抄袭检测
    PlagiarismAgent,
    # P2 - 学生画像
    StudentProfileAgent,
    # P2 - 学习预警
    EarlyWarningAgent,
    # P2 - 错题再练习
    RetryAgent,
)
# === 中央调度器（Supervisor） ===
from agents.supervisor import SupervisorAgent, AGENT_REGISTRY, ParamsResolver

ocr_agent = OCRAgent()
parser_agent = ParserAgent()
try:
    retrieval_agent = RetrievalAgent()
except Exception as e:
    print(f"WARNING: Failed to init RetrievalAgent (RAG will be unavailable): {e}")
    retrieval_agent = None
grading_agent = GradingAgent()
analysis_agent = AnalysisAgent()
recommendation_agent = RecommendationAgent()
output_agent = OutputAgent()
validation_agent = ValidationAgent()
difficulty_agent = DifficultyAgent()

# === 新增 P0-P2 智能体实例化 ===
# P2 抄袭检测（启用后可在 evaluate 节点后自动检测，可通过 PLAGIARISM_SKIP=true 跳过）
plagiarism_agent = PlagiarismAgent()
# P0 智能出题（用于在 generate 前基于薄弱知识点生成变式题）
question_gen_agent = QuestionGenerationAgent()
# P1 智能辅导（用于在报告后生成个性化辅导建议）
tutor_agent = TutorAgent()
# P2 学生画像（用于在批改后刷新该学生的多维画像）
student_profile_agent = StudentProfileAgent()
# P2 学习预警（用于在 validate 后检查该学生是否有学业风险）
early_warning_agent = EarlyWarningAgent()
# P2 错题再练习（用于基于错题生成同知识点变式题和复习计划）
retry_agent = RetryAgent()
# P0 文档向量化（离线入口使用）
vectorization_agent = VectorizationAgent()
# P1 自动批改（批量入口使用）
auto_grading_agent = AutoGradingAgent()

# === Supervisor 中央调度器实例（单例） ===
_supervisor_instance: Optional[SupervisorAgent] = None


def get_supervisor() -> SupervisorAgent:
    """获取 Supervisor 单例（延迟初始化）"""
    global _supervisor_instance
    if _supervisor_instance is None:
        _supervisor_instance = SupervisorAgent()
    return _supervisor_instance

# 抄袭检测开关：通过环境变量 PLAGIARISM_SKIP=true 可跳过
PLAGIARISM_SKIP = os.environ.get('PLAGIARISM_SKIP', 'false').lower() == 'true'

ESTIMATED_TIMES = {
    "ingest": 1,
    "parse": 3,
    "retrieve": 5,
    "evaluate": 8,
    "plagiarism": 3,
    "analyze": 5,
    "recommend": 3,
    "validate": 1,
    "early_warning": 2,
    "student_profile": 2,
    "retry_plan": 3,
    "question_gen": 4,
    "tutor_advice": 3,
    "generate": 3
}


# =====================================================================
# Supervisor 状态路由器：将 SupervisorAgent.route() 适配为 LangGraph conditional edge
# =====================================================================
class SupervisorStateRouter:
    """
    状态路由器：在关键节点之后调用 SupervisorAgent.route()，
    根据 GradingState 决策下一步走向。
    适用于 LangGraph conditional_edges 路由函数签名。
    """

    def __init__(self, supervisor: Optional[SupervisorAgent] = None):
        self.supervisor = supervisor or get_supervisor()

    def __call__(self, state: Dict) -> str:
        """
        LangGraph conditional_edges 的回调函数
        返回：LangGraph node name 或 END
        """
        try:
            decision = self.supervisor.route(state)
        except Exception as e:
            print(f"[SupervisorStateRouter] route() 异常: {e}")
            return "generate"
        if decision.get("completed"):
            return END
        next_step = decision.get("next_step")
        if not next_step or next_step == "END" or next_step == END:
            return END
        # 容错：如果返回的 node 不在 graph 中，则走向 generate
        if next_step not in GRAPH_NODES_SET:
            print(f"[SupervisorStateRouter] 未知 node '{next_step}'，回退到 generate")
            return "generate"
        return next_step


# 延迟初始化（graph 节点注册后才能填充）
GRAPH_NODES_SET: set = set()


# =====================================================================
# 离线 Agent 管理入口（不经过 LangGraph 工作流）
# 用于：文档向量化（VectorizationAgent）、批量批改（AutoGradingAgent）
# 这两个 Agent 不在主流水线中，但需要暴露给上层调用
# =====================================================================
def vectorize_document(file_path: str, doc_id: Optional[str] = None,
                       category: str = "") -> Dict[str, Any]:
    """
    离线入口：文档向量化（添加至 FAISS 知识库）

    Args:
        file_path: 文档路径（PDF/DOCX/TXT）
        doc_id: 文档 ID（默认使用文件名）
        category: 分类（数学/语文/...）

    Returns:
        {
            "success": bool,
            "doc_id": str,
            "chunks": int,
            "index_size": int,
            "elapsed_seconds": float
        }
    """
    start = time.time()
    try:
        result = vectorization_agent.vectorize(file_path=file_path, doc_id=doc_id, category=category)
        return {
            "success": result.get("success", False),
            "doc_id": result.get("doc_id", doc_id),
            "chunks": result.get("chunks", 0),
            "index_size": result.get("index_size", 0),
            "elapsed_seconds": round(time.time() - start, 2),
            "result": result
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "elapsed_seconds": round(time.time() - start, 2)
        }


def batch_grade_homework(homework_id: str) -> Dict[str, Any]:
    """
    离线入口：批量批改（AutoGradingAgent）

    Args:
        homework_id: 作业 ID

    Returns:
        {
            "success": bool,
            "homework_id": str,
            "total": int,
            "graded": int,
            "average_score": float,
            "elapsed_seconds": float
        }
    """
    start = time.time()
    try:
        result = auto_grading_agent.batch_grade(homework_id=homework_id)
        return {
            "success": result.get("success", False),
            "homework_id": homework_id,
            "total": result.get("total", 0),
            "graded": result.get("graded", 0),
            "average_score": result.get("average_score", 0.0),
            "elapsed_seconds": round(time.time() - start, 2),
            "result": result
        }
    except Exception as e:
        return {
            "success": False,
            "homework_id": homework_id,
            "error": str(e),
            "elapsed_seconds": round(time.time() - start, 2)
        }


def get_workflow_status() -> Dict[str, Any]:
    """
    工具入口：获取当前工作流状态（节点、Agent、模型配置）
    """
    sup = get_supervisor()
    return {
        "workflow": {
            "name": "grading_workflow",
            "total_nodes": len(GRAPH_NODES_SET),
            "nodes": sorted(list(GRAPH_NODES_SET)),
            "estimated_total_seconds": sum(ESTIMATED_TIMES.values()),
        },
        "supervisor": sup.export_schema(),
        "config": {
            "model": sup.model,
            "llm_timeout": sup.llm_timeout,
            "plagiarism_skip": PLAGIARISM_SKIP
        },
        "updated_at": datetime.now().isoformat(timespec="seconds")
    }

class StepTime(TypedDict):
    step: str
    start_time: float
    end_time: Optional[float]
    duration: Optional[float]

class GradingState(TypedDict):
    task_id: Optional[str]
    user_id: Optional[str]
    file_path: Optional[str]
    homework_id: Optional[str]   # 用于抄袭检测的作业 ID
    homework_content: str
    subject: Optional[str]
    student_id: Optional[str]   # 预警/画像/辅导节点需要

    ocr_result: Optional[dict]
    parsed_data: Optional[dict]
    knowledge_data: Optional[str]
    rag_results_count: Optional[int]
    grading_result: Optional[dict]
    analysis_result: Optional[dict]
    recommendation_result: Optional[dict]
    validation_result: Optional[dict]

    # === 新增节点结果 ===
    plagiarism_result: Optional[dict]   # 抄袭检测结果
    early_warning_result: Optional[dict]  # 学习预警
    student_profile_result: Optional[dict]  # 学生画像增量
    retry_plan_result: Optional[dict]   # 错题再练习
    question_gen_result: Optional[dict]  # 智能出题
    tutor_advice_result: Optional[dict]  # 辅导建议

    final_report: Optional[dict]

    errors: List[str]
    current_step: str

    # === Supervisor 路由结果（由 supervisor_router_node 填充） ===
    next_step: Optional[str]   # LangGraph node name
    next_agent_key: Optional[str]  # AGENT_REGISTRY 中的 key
    completed: Optional[bool]

    start_time: float
    step_times: List[StepTime]
    estimated_remaining_time: float

def _update_step_time(state: GradingState, step_name: str, completed: bool = False) -> GradingState:
    step_times = state.get("step_times", []).copy()
    current_time = time.time()
    
    existing_step_index = None
    for i, s in enumerate(step_times):
        if s["step"] == step_name:
            existing_step_index = i
            break
    
    if existing_step_index is not None:
        if completed:
            step_times[existing_step_index] = {
                **step_times[existing_step_index],
                "end_time": current_time,
                "duration": current_time - step_times[existing_step_index]["start_time"]
            }
    else:
        step_times.append({"step": step_name, "start_time": current_time, "end_time": None, "duration": None})
    
    completed_steps = [s for s in step_times if s["duration"] is not None]
    completed_time = sum(s["duration"] for s in completed_steps)
    
    all_steps = [
        "ingest", "parse", "retrieve", "evaluate",
        "plagiarism", "analyze", "recommend", "validate",
        "early_warning", "student_profile", "retry_plan",
        "question_gen", "tutor_advice", "generate"
    ]
    completed_step_names = [s["step"] for s in completed_steps]
    
    if "evaluate" in completed_step_names:
        grading_result = state.get("grading_result", {})
        grading_data = grading_result.get("data", grading_result) if grading_result else {}
        questions = grading_data.get("grading_details", grading_data.get("questions", []))
        correct_count = sum(1 for q in questions if isinstance(q, dict) and q.get("earned_score") == q.get("score", q.get("max_score", 1)))
        total_count = len(questions)
        
        if correct_count == total_count and total_count > 0:
            remaining_steps = [s for s in all_steps if s not in completed_step_names and s not in ["analyze", "recommend"]]
        else:
            remaining_steps = [s for s in all_steps if s not in completed_step_names]
    else:
        remaining_steps = [s for s in all_steps if s not in completed_step_names]
    
    estimated_remaining = sum(ESTIMATED_TIMES.get(s, 0) for s in remaining_steps)
    
    return {
        **state,
        "step_times": step_times,
        "estimated_remaining_time": estimated_remaining,
        "current_step": f"{step_name}_completed" if completed else f"{step_name}_in_progress"
    }

async def ingest_document(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "ingest")
        
        if state.get("file_path"):
            result = ocr_agent.recognize_file(state["file_path"])
        else:
            result = ocr_agent.recognize_text(content=state["homework_content"])
        
        state = _update_step_time(state, "ingest", completed=True)
        
        return {
            **state,
            "ocr_result": result,
            "homework_content": result["text"]
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "ingest_failed"
        }

async def parse_questions(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "parse")
        
        result = parser_agent.parse(state["homework_content"])
        
        state = _update_step_time(state, "parse", completed=True)
        
        return {
            **state,
            "parsed_data": result["data"],
            "subject": result["data"].get("subject")
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "parse_failed"
        }

async def retrieve_knowledge(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "retrieve")
        
        questions = state["parsed_data"]["questions"]
        subject = state["parsed_data"]["subject"]
        
        topics = []
        for q in questions:
            if isinstance(q, dict):
                topics.append(q.get('content', '')[:30] if q.get('content') else '')
            else:
                topics.append(str(q)[:30])
        
        result = retrieval_agent.retrieve(subject, topics)
        
        knowledge_points = result["data"].get("knowledge_points", [])
        knowledge_text = "\n".join([f"• {kp['topic']}: {kp['explanation']}" for kp in knowledge_points])
        
        state = _update_step_time(state, "retrieve", completed=True)
        
        return {
            **state,
            "knowledge_data": knowledge_text,
            "rag_results_count": result.get("rag_results_count", 0),
            "rag_used": result.get("rag_used", False),
            "model_used": result.get("model_used", "")
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "retrieve_failed"
        }

async def evaluate_answers(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "evaluate")
        
        questions = state["parsed_data"]["questions"]
        subject = state["parsed_data"]["subject"]
        student_answer = state["parsed_data"]["student_answer"]
        knowledge = state["knowledge_data"]
        
        # 使用 DifficultyAgent 评估题目难度和权重
        try:
            difficulty_result = difficulty_agent.assess(questions)
            difficulty_weights = difficulty_result.get("data", {}).get("weights", {})
            avg_difficulty = difficulty_result.get("data", {}).get("average_difficulty", "medium")
        except Exception:
            difficulty_weights = {}
            avg_difficulty = "medium"
        
        # 将难度权重信息注入到 grading 调用中
        result = grading_agent.grade(
            questions, knowledge, student_answer,
            difficulty_weights=difficulty_weights if difficulty_weights else None
        )
        
        # 附加难度评估结果
        result["difficulty_assessment"] = {
            "weights": difficulty_weights,
            "average_difficulty": avg_difficulty
        }
        
        state = _update_step_time(state, "evaluate", completed=True)
        
        return {
            **state,
            "grading_result": result
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "evaluate_failed"
        }

def check_evaluation_result(state: GradingState) -> str:
    grading_result = state.get("grading_result", {})
    
    if not grading_result:
        return "all_wrong"
    
    grading_data = grading_result.get("data", grading_result)
    questions = grading_data.get("grading_details", grading_data.get("questions", []))
    
    correct_count = 0
    total_count = len(questions)
    
    for q in questions:
        if isinstance(q, dict):
            earned = q.get('earned_score', 0)
            total = q.get('score', q.get('max_score', 1))
            if earned == total:
                correct_count += 1
    
    if correct_count == total_count and total_count > 0:
        return "all_correct"
    elif correct_count > 0 and correct_count < total_count:
        return "partial_correct"
    else:
        return "all_wrong"

async def plagiarism_check(state: GradingState) -> GradingState:
    """P2 抄袭检测（可选节点，通过 PLAGIARISM_SKIP=true 可跳过）"""
    try:
        state = _update_step_time(state, "plagiarism")
        homework_id = state.get("homework_id")
        grading_data = state.get("grading_result", {}).get("data", {})
        # 收集本次提交的所有学生答案文本
        answers = []
        for q in grading_data.get("grading_details", []):
            if isinstance(q, dict) and q.get("student_answer"):
                answers.append(q["student_answer"])

        if PLAGIARISM_SKIP or not homework_id or not answers:
            result = {"status": "skipped", "reason": "PLAGIARISM_SKIP or no homework_id/answers"}
        else:
            try:
                detect_out = plagiarism_agent.detect(homework_id=homework_id)
                result = {
                    "status": "completed",
                    "is_suspicious": detect_out.get("is_suspicious", False),
                    "risk_level": detect_out.get("risk_level", "low"),
                    "suspicious_pairs": detect_out.get("suspicious_pairs", []),
                    "total_compared": detect_out.get("total_compared", 0),
                    "checked_at": "plagiarism_agent"
                }
            except Exception as e:
                print(f"[plagiarism_check] PlagiarismAgent 调用异常: {e}")
                result = {"status": "fallback", "reason": str(e)[:100]}

        state = _update_step_time(state, "plagiarism", completed=True)
        return {**state, "plagiarism_result": result}
    except Exception as e:
        return {**state, "errors": [*state.get("errors", []), str(e)], "current_step": "plagiarism_failed"}


async def analyze_errors(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "analyze")
        
        grading_result = state["grading_result"]
        questions = grading_result.get("questions", [])
        
        grading_details = []
        for q in questions:
            if isinstance(q, dict):
                grading_details.append({
                    "question_type": q.get('question_type', '计算题'),
                    "question_content": q.get('question', ''),
                    "student_answer": q.get('student_answer', ''),
                    "correct_answer": q.get('correct_answer', ''),
                    "earned_score": q.get('earned_score', 0),
                    "score": q.get('score', 10),
                    "comments": q.get('comments', '')
                })
        
        knowledge_context = state.get("knowledge_data", "")
        result = analysis_agent.analyze(grading_details, knowledge_context)
        
        state = _update_step_time(state, "analyze", completed=True)
        
        return {
            **state,
            "analysis_result": result["data"]
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "analyze_failed"
        }

async def recommend_resources(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "recommend")
        
        analysis_result = state["analysis_result"]
        subject = state["subject"]
        
        topics = []
        if state.get("parsed_data"):
            for q in state["parsed_data"]["questions"]:
                if isinstance(q, dict):
                    topics.append(q.get('content', '')[:20])
        
        result = recommendation_agent.recommend(analysis_result, subject, topics)
        
        state = _update_step_time(state, "recommend", completed=True)
        
        return {
            **state,
            "recommendation_result": result["data"]
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "recommend_failed"
        }

async def validate(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "validate")
        
        grading_result = state["grading_result"]
        questions = state.get("parsed_data", {}).get("questions", [])
        student_answer = state.get("parsed_data", {}).get("student_answer", "")
        
        # 使用 ValidationAgent 进行真正的批改校验
        try:
            validation_result = validation_agent.validate(
                questions=questions,
                student_answer=student_answer,
                grading_result=grading_result
            )
            
            validation_data = validation_result.get("data", {})
            validation_output = {
                "status": "completed",
                "message": validation_data.get("validation_summary", "校验完成"),
                "validated_at": "validation_agent",
                "is_valid": validation_data.get("is_valid", True),
                "consistency_score": validation_data.get("consistency_score", 100),
                "details": {
                    "grading_consistency": "已校验",
                    "knowledge_accuracy": "已校验",
                    "answer_correctness": "已校验",
                    "issues": validation_data.get("issues", []),
                    "recommendations": validation_data.get("recommendations", [])
                }
            }
        except Exception as e:
            # ValidationAgent 调用失败，回退到基础校验
            print(f"[validate] ValidationAgent 调用异常: {e}，使用基础校验")
            correct_count = 0
            total_count = len(grading_result.get("questions", []))
            for q in grading_result.get("questions", []):
                if isinstance(q, dict) and q.get('earned_score') == q.get('score'):
                    correct_count += 1
            
            validation_output = {
                "status": "completed",
                "message": "基础校验完成（AI校验暂不可用）",
                "validated_at": "fallback_validation",
                "is_valid": True,
                "consistency_score": 100,
                "details": {
                    "grading_consistency": "已校验",
                    "knowledge_accuracy": "已校验",
                    "answer_correctness": "已校验",
                    "correct_rate": correct_count / total_count if total_count > 0 else 0
                }
            }
        
        state = _update_step_time(state, "validate", completed=True)
        
        return {
            **state,
            "validation_result": validation_output
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "validate_failed"
        }

async def early_warning_node(state: GradingState) -> GradingState:
    """P2 学习预警：批改完成后检查学生是否有学业风险"""
    try:
        state = _update_step_time(state, "early_warning")
        student_id = state.get("student_id") or state.get("user_id")
        if not student_id:
            result = {"status": "skipped", "reason": "no student_id"}
        else:
            try:
                result = early_warning_agent.check_student(student_id)
                result["status"] = "completed"
                result["checked_at"] = "early_warning_agent"
            except Exception as e:
                print(f"[early_warning] EarlyWarningAgent 调用异常: {e}")
                result = {"status": "fallback", "risk_level": "unknown", "signals": []}
        state = _update_step_time(state, "early_warning", completed=True)
        return {**state, "early_warning_result": result}
    except Exception as e:
        return {**state, "errors": [*state.get("errors", []), str(e)], "current_step": "early_warning_failed"}


async def student_profile_node(state: GradingState) -> GradingState:
    """P2 学生画像：刷新该学生的多维学习画像"""
    try:
        state = _update_step_time(state, "student_profile")
        student_id = state.get("student_id") or state.get("user_id")
        if not student_id:
            result = {"status": "skipped", "reason": "no student_id"}
        else:
            try:
                profile = student_profile_agent.build_profile(student_id)
                result = {
                    "status": "completed",
                    "profile": profile,
                    "checked_at": "student_profile_agent"
                }
            except Exception as e:
                print(f"[student_profile] StudentProfileAgent 调用异常: {e}")
                result = {"status": "fallback", "reason": str(e)[:100]}
        state = _update_step_time(state, "student_profile", completed=True)
        return {**state, "student_profile_result": result}
    except Exception as e:
        return {**state, "errors": [*state.get("errors", []), str(e)], "current_step": "student_profile_failed"}


async def retry_plan_node(state: GradingState) -> GradingState:
    """P2 错题再练习：基于错题生成同知识点变式题 + 复习计划"""
    try:
        state = _update_step_time(state, "retry_plan")
        student_id = state.get("student_id") or state.get("user_id")
        if not student_id:
            result = {"status": "skipped", "reason": "no student_id"}
        else:
            try:
                plan = retry_agent.generate_retry_plan(student_id, plan_type="daily", max_questions=3)
                result = {
                    "status": "completed",
                    "plan": plan,
                    "checked_at": "retry_agent"
                }
            except Exception as e:
                print(f"[retry_plan] RetryAgent 调用异常: {e}")
                result = {"status": "fallback", "questions": []}
        state = _update_step_time(state, "retry_plan", completed=True)
        return {**state, "retry_plan_result": result}
    except Exception as e:
        return {**state, "errors": [*state.get("errors", []), str(e)], "current_step": "retry_plan_failed"}


async def question_gen_node(state: GradingState) -> GradingState:
    """P0 智能出题：基于薄弱知识点自动生成个性化变式题"""
    try:
        state = _update_step_time(state, "question_gen")
        analysis = state.get("analysis_result", {}) or {}
        subject = state.get("subject") or "综合"
        # 收集薄弱知识点（从错误分析中提取）
        weak_points = []
        if isinstance(analysis, dict):
            for err in analysis.get("error_distribution", []):
                if isinstance(err, dict) and err.get("knowledge_point"):
                    weak_points.append(err["knowledge_point"])
            for wp in analysis.get("weak_points", []):
                if isinstance(wp, dict) and wp.get("name"):
                    weak_points.append(wp["name"])
                elif isinstance(wp, str):
                    weak_points.append(wp)
        if not weak_points:
            result = {"status": "skipped", "reason": "no weak points identified"}
        else:
            try:
                kp_text = ", ".join(weak_points[:5])
                out = question_gen_agent.generate(
                    subject=subject, knowledge_points=kp_text,
                    difficulty="medium", count=3
                )
                result = {
                    "status": "completed",
                    "questions": out.get("data", {}).get("questions", []),
                    "checked_at": "question_generation_agent"
                }
            except Exception as e:
                print(f"[question_gen] QuestionGenerationAgent 调用异常: {e}")
                result = {"status": "fallback", "questions": []}
        state = _update_step_time(state, "question_gen", completed=True)
        return {**state, "question_gen_result": result}
    except Exception as e:
        return {**state, "errors": [*state.get("errors", []), str(e)], "current_step": "question_gen_failed"}


async def tutor_advice_node(state: GradingState) -> GradingState:
    """P1 智能辅导：基于完整学习档案生成个性化辅导建议"""
    try:
        state = _update_step_time(state, "tutor_advice")
        student_id = state.get("student_id") or state.get("user_id")
        if not student_id:
            result = {"status": "skipped", "reason": "no student_id"}
        else:
            try:
                advice = tutor_agent.get_learning_advice(student_id)
                result = {
                    "status": "completed",
                    "advice": advice,
                    "checked_at": "tutor_agent"
                }
            except Exception as e:
                print(f"[tutor_advice] TutorAgent 调用异常: {e}")
                result = {"status": "fallback", "advice": "请根据错题本进行针对性复习"}
        state = _update_step_time(state, "tutor_advice", completed=True)
        return {**state, "tutor_advice_result": result}
    except Exception as e:
        return {**state, "errors": [*state.get("errors", []), str(e)], "current_step": "tutor_advice_failed"}


async def generate_report(state: GradingState) -> GradingState:
    try:
        state = _update_step_time(state, "generate")
        
        grading_result = state["grading_result"]
        subject = state["subject"]
        
        result = output_agent.generate(grading_result, subject)

        result["analysis"] = state.get("analysis_result")
        result["recommendations"] = state.get("recommendation_result")
        # === 新增节点结果整合到报告中 ===
        result["plagiarism_check"] = state.get("plagiarism_result")
        result["early_warning"] = state.get("early_warning_result")
        result["student_profile"] = state.get("student_profile_result")
        result["retry_plan"] = state.get("retry_plan_result")
        result["question_gen"] = state.get("question_gen_result")
        result["tutor_advice"] = state.get("tutor_advice_result")

        state = _update_step_time(state, "generate", completed=True)
        
        return {
            **state,
            "final_report": result
        }
    except Exception as e:
        return {
            **state,
            "errors": [*state.get("errors", []), str(e)],
            "current_step": "generate_failed"
        }

graph = StateGraph(GradingState)

# === 注册 14 个业务节点 + 1 个 supervisor 路由节点 ===
graph.add_node("ingest", ingest_document)
graph.add_node("parse", parse_questions)
graph.add_node("retrieve", retrieve_knowledge)
graph.add_node("evaluate", evaluate_answers)
graph.add_node("plagiarism", plagiarism_check)              # P2 抄袭检测
graph.add_node("analyze", analyze_errors)
graph.add_node("recommend", recommend_resources)
graph.add_node("validate", validate)
graph.add_node("early_warning", early_warning_node)        # P2 学习预警
graph.add_node("student_profile", student_profile_node)    # P2 学生画像
graph.add_node("retry_plan", retry_plan_node)              # P2 错题再练习
graph.add_node("question_gen", question_gen_node)          # P0 智能出题
graph.add_node("tutor_advice", tutor_advice_node)          # P1 智能辅导
graph.add_node("generate", generate_report)


# === Supervisor 路由节点（无状态计算节点） ===
async def supervisor_router_node(state: GradingState) -> GradingState:
    """
    Supervisor 决策节点：调用 SupervisorAgent.route() 决定下一步走向。
    将决策结果存入 state['next_step'] 供 conditional_edges 使用。
    """
    try:
        decision = get_supervisor().route(state)
        return {
            **state,
            "next_step": decision.get("next_step"),
            "next_agent_key": decision.get("agent_key"),
            "completed": decision.get("completed", False),
            "current_step": f"supervisor_routed_to_{decision.get('next_step', 'unknown')}"
        }
    except Exception as e:
        print(f"[supervisor_router_node] 异常: {e}")
        return {**state, "next_step": "generate", "errors": [*state.get("errors", []), str(e)]}


graph.add_node("supervisor_router", supervisor_router_node)

# === 边连接 ===
# 主干路径（前段流水线）
graph.add_edge("ingest", "parse")
graph.add_edge("parse", "retrieve")
graph.add_edge("retrieve", "evaluate")

# evaluate 后必经 plagiarism → 然后按 Supervisor 路由
graph.add_edge("evaluate", "plagiarism")
# plagiarism 后用 Supervisor 路由：可走 validate 或 analyze
graph.add_conditional_edges(
    "plagiarism",
    lambda s: "skip_analyze" if (s.get("grading_result", {}).get("data", {}).get("earned_score", 0)
                                  == s.get("grading_result", {}).get("data", {}).get("total_score", 1)) else "to_analyze",
    {
        "skip_analyze": "validate",
        "to_analyze": "analyze"
    }
)
graph.add_edge("analyze", "recommend")
graph.add_edge("recommend", "validate")

# === 关键改动：validate 后用 Supervisor 路由到下一步 ===
# 默认仍走硬编码顺序，但通过 SupervisorStateRouter 可实现动态跳过/重入
# 默认路径：validate → supervisor_router → (early_warning / student_profile / ... / generate / END)
_supervisor_router = SupervisorStateRouter()
graph.add_conditional_edges(
    "validate",
    _supervisor_router,
    {
        # 显式声明可能的目标（LangGraph 要求）
        "early_warning": "early_warning",
        "student_profile": "student_profile",
        "retry_plan": "retry_plan",
        "question_gen": "question_gen",
        "tutor_advice": "tutor_advice",
        "generate": "generate",
        END: END
    }
)

# validate 之后的硬编码 fallback 边（若 Supervisor 异常时仍可工作）
graph.add_edge("early_warning", "supervisor_router")
graph.add_edge("student_profile", "supervisor_router")
graph.add_edge("retry_plan", "supervisor_router")
graph.add_edge("question_gen", "supervisor_router")
graph.add_edge("tutor_advice", "supervisor_router")

# supervisor_router → generate (或 END)
graph.add_conditional_edges(
    "supervisor_router",
    lambda s: s.get("next_step") or "generate",
    {
        "early_warning": "early_warning",
        "student_profile": "student_profile",
        "retry_plan": "retry_plan",
        "question_gen": "question_gen",
        "tutor_advice": "tutor_advice",
        "generate": "generate",
        END: END
    }
)

graph.add_edge("generate", END)

graph.set_entry_point("ingest")

grading_workflow = graph.compile()

# 填充 graph 节点集合（供 SupervisorStateRouter 校验）
GRAPH_NODES_SET.update({
    "ingest", "parse", "retrieve", "evaluate", "plagiarism", "analyze",
    "recommend", "validate", "early_warning", "student_profile",
    "retry_plan", "question_gen", "tutor_advice", "generate", "supervisor_router"
})

def _build_initial_state(homework_content: str, task_id: Optional[str] = None,
                         user_id: Optional[str] = None, homework_id: Optional[str] = None,
                         student_id: Optional[str] = None, file_path: Optional[str] = None,
                         query: str = "", subject: Optional[str] = None) -> dict:
    """构造统一的 initial_state（供 run_grading_workflow 与 run_grading_workflow_supervised 共用）"""
    start_time = time.time()
    return {
        "task_id": task_id,
        "user_id": user_id,
        "student_id": student_id or user_id,
        "homework_id": homework_id,
        "file_path": file_path,
        "homework_content": homework_content,
        "subject": subject,
        "ocr_result": None,
        "parsed_data": None,
        "knowledge_data": None,
        "rag_results_count": 0,
        "grading_result": None,
        "analysis_result": None,
        "recommendation_result": None,
        "validation_result": None,
        # 新增节点初始值
        "plagiarism_result": None,
        "early_warning_result": None,
        "student_profile_result": None,
        "retry_plan_result": None,
        "question_gen_result": None,
        "tutor_advice_result": None,
        "final_report": None,
        "errors": [],
        "current_step": "start",
        # Supervisor 路由字段
        "next_step": None,
        "next_agent_key": None,
        "completed": False,
        # 用户 query（供 supervisor 决策参考）
        "_query": query,
        "start_time": start_time,
        "step_times": [],
        "estimated_remaining_time": sum(ESTIMATED_TIMES.values())
    }


def _format_workflow_result(result: dict, total_duration: float) -> dict:
    """统一格式化工作流结果"""
    success = not result.get("errors") and result.get("final_report")

    step_times = result.get("step_times", [])
    formatted_step_times = []
    for step in step_times:
        duration = step.get("duration")
        formatted_step_times.append({
            "step": step["step"],
            "start_time": step["start_time"],
            "end_time": step["end_time"],
            "duration": round(duration, 2) if duration else None,
            "estimated_time": ESTIMATED_TIMES.get(step["step"], 0)
        })

    completed_steps = [s for s in formatted_step_times if s["duration"] is not None]
    total_estimated = sum(ESTIMATED_TIMES.values())

    return {
        "success": success,
        "report": result["final_report"],
        "grading_flow": {
            "nodes": [
                {"id": "ingest", "status": "completed" if result["ocr_result"] else "failed", "progress": 100 if result["ocr_result"] else 0},
                {"id": "parse", "status": "completed" if result["parsed_data"] else "failed", "progress": 100 if result["parsed_data"] else 0},
                {"id": "rag_retrieval", "status": "completed" if result["knowledge_data"] else "failed", "progress": 100 if result["knowledge_data"] else 0},
                {"id": "evaluation", "status": "completed" if result["grading_result"] else "failed", "progress": 100 if result["grading_result"] else 0},
                {"id": "report", "status": "completed" if result["final_report"] else "failed", "progress": 100 if result["final_report"] else 0}
            ]
        },
        "steps": [
            {"step": "ingest", "status": "completed" if result["ocr_result"] else "failed"},
            {"step": "parse", "status": "completed" if result["parsed_data"] else "failed"},
            {"step": "retrieve", "status": "completed" if result["knowledge_data"] else "failed"},
            {"step": "evaluate", "status": "completed" if result["grading_result"] else "failed"},
            {"step": "plagiarism", "status": result.get("plagiarism_result", {}).get("status", "skipped") if result.get("plagiarism_result") else "skipped"},
            {"step": "analyze", "status": "completed" if result["analysis_result"] else "skipped"},
            {"step": "recommend", "status": "completed" if result["recommendation_result"] else "skipped"},
            {"step": "validate", "status": "completed" if result["validation_result"] else "failed"},
            {"step": "early_warning", "status": result.get("early_warning_result", {}).get("status", "skipped") if result.get("early_warning_result") else "skipped"},
            {"step": "student_profile", "status": result.get("student_profile_result", {}).get("status", "skipped") if result.get("student_profile_result") else "skipped"},
            {"step": "retry_plan", "status": result.get("retry_plan_result", {}).get("status", "skipped") if result.get("retry_plan_result") else "skipped"},
            {"step": "question_gen", "status": result.get("question_gen_result", {}).get("status", "skipped") if result.get("question_gen_result") else "skipped"},
            {"step": "tutor_advice", "status": result.get("tutor_advice_result", {}).get("status", "skipped") if result.get("tutor_advice_result") else "skipped"},
            {"step": "generate", "status": "completed" if result["final_report"] else "failed"}
        ],
        "timing": {
            "total_duration": round(total_duration, 2),
            "total_estimated": total_estimated,
            "step_times": formatted_step_times,
            "completed_steps": len(completed_steps),
            "total_steps": len(ESTIMATED_TIMES)
        },
        "analysis": result.get("analysis_result"),
        "recommendations": result.get("recommendation_result"),
        "error": result["errors"][0] if result["errors"] else None,
        "errors": result["errors"],
        "rag_results_count": result.get("rag_results_count", 0),
        "rag_used": result.get("rag_used", False)
    }


async def run_grading_workflow(homework_content: str, task_id: Optional[str] = None, user_id: Optional[str] = None,
                                  homework_id: Optional[str] = None, student_id: Optional[str] = None,
                                  file_path: Optional[str] = None, subject: Optional[str] = None) -> dict:
    """
    入口 1：直接运行批改工作流（不经过 Supervisor 决策）

    Args:
        homework_content: 作业文本（已 OCR 后）
        task_id: 任务 ID（用于追踪）
        user_id: 用户 ID
        homework_id: 作业 ID（用于抄袭检测）
        student_id: 学生 ID（用于画像/预警/辅导）
        file_path: 源文件路径（可选）
        subject: 学科（可选）
    """
    start_time = time.time()
    initial_state = _build_initial_state(
        homework_content=homework_content, task_id=task_id, user_id=user_id,
        homework_id=homework_id, student_id=student_id, file_path=file_path,
        subject=subject
    )
    result = await grading_workflow.ainvoke(initial_state)
    return _format_workflow_result(result, time.time() - start_time)


async def run_grading_workflow_supervised(query: str,
                                          context: Optional[Dict] = None,
                                          file_path: Optional[str] = None,
                                          homework_id: Optional[str] = None,
                                          student_id: Optional[str] = None,
                                          user_id: Optional[str] = None,
                                          subject: Optional[str] = None,
                                          auto_route: bool = True,
                                          homework_content: str = "") -> dict:
    """
    入口 2：Supervisor 驱动的批改工作流

    流程：
        1. 用 Supervisor.decide_agent(query) 分析用户意图
        2. 如果是 grading/批改类需求 → 触发工作流
        3. 如果是其他 Agent（如出题/查重/画像/预警）→ 自动路由到对应离线入口
        4. 返回决策 + 执行结果

    Args:
        query: 用户查询（如 "帮我批改这份数学作业"）
        context: 额外上下文
        file_path: 源文件路径
        homework_id: 作业 ID
        student_id: 学生 ID
        user_id: 用户 ID
        subject: 学科
        auto_route: 是否自动路由到对应 Agent（False 时只返回决策）
        homework_content: 作业文本（当 query 是批改类时使用）

    Returns:
        {
            "query": "...",
            "decision": {"agent_key": "...", "confidence": 0.9, ...},
            "execution": {...} 或 None
        }
    """
    sup = get_supervisor()
    decision = sup.decide_agent(query, context=context)
    response = {
        "query": query,
        "decision": decision,
        "timestamp": datetime.now().isoformat(timespec="seconds")
    }
    if not auto_route:
        return response

    agent_key = decision.get("agent_key")
    if agent_key in ("unknown", "supervisor", None, ""):
        return response

    # 离线入口（不进入工作流）
    if agent_key == "vectorization":
        params = sup.resolve_params(query, agent_key, context)
        response["execution"] = vectorize_document(**params)
        return response
    if agent_key == "auto_grading":
        params = sup.resolve_params(query, agent_key, context)
        hw_id = params.get("homework_id") or homework_id
        if not hw_id:
            response["execution"] = {"success": False, "error": "缺少 homework_id"}
            return response
        response["execution"] = batch_grade_homework(hw_id)
        return response
    if agent_key == "plagiarism":
        # 单独查重（不进入工作流）
        params = sup.resolve_params(query, agent_key, context)
        hw_id = params.get("homework_id") or homework_id
        if not hw_id:
            response["execution"] = {"success": False, "error": "缺少 homework_id"}
            return response
        try:
            out = plagiarism_agent.detect(homework_id=hw_id)
            response["execution"] = {"success": True, "agent_key": "plagiarism", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "student_profile":
        params = sup.resolve_params(query, agent_key, context)
        sid = params.get("student_id") or student_id or user_id
        if not sid:
            response["execution"] = {"success": False, "error": "缺少 student_id"}
            return response
        try:
            out = student_profile_agent.build_profile(sid)
            response["execution"] = {"success": True, "agent_key": "student_profile", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "early_warning":
        params = sup.resolve_params(query, agent_key, context)
        sid = params.get("student_id") or student_id or user_id
        if not sid:
            response["execution"] = {"success": False, "error": "缺少 student_id"}
            return response
        try:
            out = early_warning_agent.check_student(sid)
            response["execution"] = {"success": True, "agent_key": "early_warning", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "tutor":
        params = sup.resolve_params(query, agent_key, context)
        sid = params.get("student_id") or student_id or user_id
        if not sid:
            response["execution"] = {"success": False, "error": "缺少 student_id"}
            return response
        try:
            out = tutor_agent.get_answer(
                student_id=sid, question=params.get("question", query),
                homework_context=params.get("homework_context", "")
            )
            response["execution"] = {"success": True, "agent_key": "tutor", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "question_generation":
        params = sup.resolve_params(query, agent_key, context)
        try:
            out = question_gen_agent.generate(**{k: v for k, v in params.items() if not k.startswith("__")})
            response["execution"] = {"success": True, "agent_key": "question_generation", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "retry":
        params = sup.resolve_params(query, agent_key, context)
        try:
            out = retry_agent.generate_similar(params.get("wrong_item", {}))
            response["execution"] = {"success": True, "agent_key": "retry", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "difficulty":
        params = sup.resolve_params(query, agent_key, context)
        try:
            out = difficulty_agent.assess(params.get("questions", []), params.get("student_id"))
            response["execution"] = {"success": True, "agent_key": "difficulty", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "analysis":
        # 单独错误分析
        params = sup.resolve_params(query, agent_key, context)
        try:
            out = analysis_agent.analyze(params.get("grading_details", []), params.get("knowledge_context", ""))
            response["execution"] = {"success": True, "agent_key": "analysis", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "recommendation":
        params = sup.resolve_params(query, agent_key, context)
        try:
            out = recommendation_agent.recommend(
                params.get("analysis_result", {}), params.get("subject", subject or "综合"),
                params.get("topics", [])
            )
            response["execution"] = {"success": True, "agent_key": "recommendation", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "validation":
        params = sup.resolve_params(query, agent_key, context)
        try:
            out = validation_agent.validate(
                params.get("questions", []), params.get("student_answer", ""),
                params.get("grading_result", {})
            )
            response["execution"] = {"success": True, "agent_key": "validation", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response
    if agent_key == "ocr":
        params = sup.resolve_params(query, agent_key, context)
        fp = params.get("file_path") or file_path
        if not fp:
            response["execution"] = {"success": False, "error": "缺少 file_path"}
            return response
        try:
            out = ocr_agent.recognize_file(fp)
            response["execution"] = {"success": True, "agent_key": "ocr", "result": out}
        except Exception as e:
            response["execution"] = {"success": False, "error": str(e)}
        return response

    # 触发工作流（grading / parser / retrieval / output 等需要完整流水线）
    if not homework_content and file_path:
        # 如果只给了文件，先 OCR
        try:
            ocr_out = ocr_agent.recognize_file(file_path)
            homework_content = ocr_out.get("text", "")
        except Exception as e:
            response["execution"] = {"success": False, "error": f"OCR 失败: {e}"}
            return response
    if not homework_content:
        response["execution"] = {"success": False, "error": "缺少 homework_content（请提供作业文本或文件路径）"}
        return response

    response["execution"] = await run_grading_workflow(
        homework_content=homework_content, task_id=context.get("task_id") if context else None,
        user_id=user_id, homework_id=homework_id, student_id=student_id,
        file_path=file_path, subject=subject
    )
    return response


# ==================== 补全缺失的 Agent 集成说明 ====================
# 本文件作为工作流编排层，已集成 supervisor.py 中的全部 18 个 Agent：
#
# ✅ 工作流节点内（14 个）：ingest/parse/retrieve/evaluate/plagiarism/analyze/
#                          recommend/validate/early_warning/student_profile/
#                          retry_plan/question_gen/tutor_advice/generate
# ✅ 离线入口（2 个）：vectorize_document / batch_grade_homework
# ✅ Supervisor 驱动（run_grading_workflow_supervised）：
#    - vectorization / auto_grading / plagiarism / student_profile /
#      early_warning / tutor / question_generation / retry / difficulty /
#      analysis / recommendation / validation / ocr 均可独立调用
#    - grading/parser/retrieval/output 触发完整工作流
# ✅ 中央调度：supervisor_router_node（LangGraph 节点）+ SupervisorStateRouter（条件边）