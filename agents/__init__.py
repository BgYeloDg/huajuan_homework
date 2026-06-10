"""
Agent模块包初始化

导出所有可用的AI Agent组件：

【核心 Agent（原有）】
- ParserAgent: 作业解析智能体
- RetrievalAgent: 知识检索智能体
- GradingAgent: 作业批改智能体
- ValidationAgent: 批改校验智能体
- OutputAgent: 报告输出智能体
- SupervisorAgent: 流程调度智能体
- OCRAgent: 文本识别智能体
- AnalysisAgent: 错误分析智能体
- RecommendationAgent: 学习推荐智能体

【新增 Agent（P0-P3 优先级）】
- VectorizationAgent: 文档向量化智能体（P0）
- QuestionGenerationAgent: 智能出题智能体（P0）
- TutorAgent: 智能辅导智能体（P1）
- AutoGradingAgent: 自动批改智能体（P1）
- PlagiarismAgent: 抄袭检测智能体（P2）
- StudentProfileAgent: 学生画像智能体（P2）
- EarlyWarningAgent: 学习预警智能体（P2）
- RetryAgent: 错题再练习智能体（P2）
- DifficultyAgent: 难度评估智能体（P3）
"""

from .parser_agent import ParserAgent
from .retrieval_agent import RetrievalAgent
from .grading_agent import GradingAgent
from .validation_agent import ValidationAgent
from .output_agent import OutputAgent
from .supervisor import SupervisorAgent
from .ocr_agent import OCRAgent
from .analysis_agent import AnalysisAgent
from .recommendation_agent import RecommendationAgent

# 新增 Agent
from .vectorization_agent import VectorizationAgent
from .question_generation_agent import QuestionGenerationAgent
from .tutor_agent import TutorAgent
from .auto_grading_agent import AutoGradingAgent
from .plagiarism_agent import PlagiarismAgent
from .student_profile_agent import StudentProfileAgent
from .early_warning_agent import EarlyWarningAgent
from .retry_agent import RetryAgent
from .difficulty_agent import DifficultyAgent

# 公开接口列表
__all__ = [
    "ParserAgent",
    "RetrievalAgent",
    "GradingAgent",
    "ValidationAgent",
    "OutputAgent",
    "SupervisorAgent",
    "OCRAgent",
    "AnalysisAgent",
    "RecommendationAgent",
    # 新增
    "VectorizationAgent",
    "QuestionGenerationAgent",
    "TutorAgent",
    "AutoGradingAgent",
    "PlagiarismAgent",
    "StudentProfileAgent",
    "EarlyWarningAgent",
    "RetryAgent",
    "DifficultyAgent",
]