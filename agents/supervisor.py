"""
流程调度智能体模块（Supervisor / Router）

负责根据当前需求（学生/教师的请求）判断应调用哪个智能体，
是整个多 Agent 系统的中央调度器。

核心能力：
1. **意图识别**：通过关键词/LLM 分析用户请求，判断调用哪个 Agent
2. **Agent 注册表**：统一管理 18 个 Agent 的能力描述、参数、调用方式
3. **状态感知路由**：结合工作流当前状态，决策下一步 Agent
4. **执行分发**：route() 返回决策，execute_agent() 实际调用
5. **参数自动装配**：params_resolver() 从 query 中自动抽取 Agent 所需参数
6. **多轮对话**：chat_loop() 支持带历史 context 的连续对话

工作模式：
    用户请求 → Supervisor.decide_agent() → 选择 Agent
                              ↓
                       params_resolver() 自动补全参数
                              ↓
                       execute_agent() 调用 → 返回结果

覆盖的 18 个 Agent（含缺失补全）：
  - 核心 9 个：OCR、Parser、Retrieval、Grading、Validation、Output、Analysis、Recommendation、Supervisor
  - 扩展 9 个：Vectorization、QuestionGeneration、AutoGrading、Tutor、Plagiarism、
                StudentProfile、EarlyWarning、Retry、Difficulty

版本：V1.1 增强版（补全功能）
"""

import os
import re
import json
import asyncio
import inspect
import traceback
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable, Union, Tuple

from utils.llm_client import LLMClient


# =====================================================================
# Agent 注册表：描述每个 Agent 的能力、参数、典型场景
# 新增字段：
#   - method_signature: 方法签名（参数名+默认值+类型）
#   - example_input: 调用样例
#   - required_params: 必填参数
#   - optional_params: 可选参数
# =====================================================================
AGENT_REGISTRY: Dict[str, Dict[str, Any]] = {
    # ---------------- 核心批改流水线 ----------------
    "ocr": {
        "class_name": "OCRAgent",
        "module": "agents.ocr_agent",
        "category": "core",
        "description": "从文件/图片中提取文本内容（支持 PDF/Word/图片 OCR）",
        "method": "recognize_file",
        "params": ["file_path"],
        "required_params": ["file_path"],
        "optional_params": [],
        "method_signature": {"file_path": str},
        "example_input": {"file_path": "/uploads/homework.pdf"},
        "triggers": ["识别文件", "识别图片", "OCR", "图片转文字", "PDF 解析", "扫描件", "提取文字", "识别"],
        "example_queries": ["识别这张作业图片", "把 PDF 转成文字"]
    },
    "parser": {
        "class_name": "ParserAgent",
        "module": "agents.parser_agent",
        "category": "core",
        "description": "将原始作业文本解析为结构化题目列表（学科、题型、分值、参考答案）",
        "method": "parse",
        "params": ["homework_content"],
        "required_params": ["homework_content"],
        "optional_params": [],
        "method_signature": {"homework_content": str},
        "example_input": {"homework_content": "1. 求解方程 x^2 + 2x + 1 = 0"},
        "triggers": ["解析作业", "提取题目", "结构化", "分析题型"],
        "example_queries": ["解析这份作业的内容"]
    },
    "retrieval": {
        "class_name": "RetrievalAgent",
        "module": "agents.retrieval_agent",
        "category": "core",
        "description": "结合 RAG 从 FAISS 知识库检索知识点，LLM 生成讲解与评分标准",
        "method": "retrieve",
        "params": ["subject", "topics"],
        "required_params": ["subject"],
        "optional_params": ["topics"],
        "method_signature": {"subject": str, "topics": list},
        "example_input": {"subject": "数学", "topics": ["导数", "微分"]},
        "triggers": ["查找知识点", "知识检索", "RAG", "相关概念", "教学要点"],
        "example_queries": ["查一下运筹学的相关知识点"]
    },
    "grading": {
        "class_name": "GradingAgent",
        "module": "agents.grading_agent",
        "category": "core",
        "description": "逐题评分，生成评语、错误点与改进建议",
        "method": "grade",
        "params": ["questions", "knowledge", "student_answer"],
        "required_params": ["questions", "student_answer"],
        "optional_params": ["knowledge", "difficulty_weights"],
        "method_signature": {
            "questions": list,
            "knowledge": str,
            "student_answer": str,
            "difficulty_weights": dict
        },
        "example_input": {
            "questions": [{"content": "求解方程...", "score": 10}],
            "student_answer": "x = 1",
            "knowledge": "一元二次方程..."
        },
        "triggers": ["批改作业", "批改", "判分", "批阅", "打分", "评分", "给分"],
        "example_queries": ["帮我批改这份作业"]
    },
    "validation": {
        "class_name": "ValidationAgent",
        "module": "agents.validation_agent",
        "category": "core",
        "description": "检查批改准确性、完整性、一致性，识别评分计算错误",
        "method": "validate",
        "params": ["questions", "student_answer", "grading_result"],
        "required_params": ["grading_result"],
        "optional_params": ["questions", "student_answer"],
        "method_signature": {
            "questions": list,
            "student_answer": str,
            "grading_result": dict
        },
        "example_input": {"grading_result": {"earned_score": 80, "total_score": 100}},
        "triggers": ["复查", "复核", "校验", "验证批改", "检查评分"],
        "example_queries": ["AI 复查一下刚才的批改结果"]
    },
    "output": {
        "class_name": "OutputAgent",
        "module": "agents.output_agent",
        "category": "core",
        "description": "汇总生成详细报告（总分/薄弱点/易错点/改进计划）",
        "method": "generate",
        "params": ["grading_result", "subject"],
        "required_params": ["grading_result"],
        "optional_params": ["subject"],
        "method_signature": {"grading_result": dict, "subject": str},
        "example_input": {"grading_result": {"earned_score": 85, "total_score": 100}, "subject": "数学"},
        "triggers": ["生成报告", "输出结果", "总结", "汇总报告"],
        "example_queries": ["生成批改报告"]
    },
    "analysis": {
        "class_name": "AnalysisAgent",
        "module": "agents.analysis_agent",
        "category": "core",
        "description": "识别错误类型（概念混淆/计算失误/逻辑断层/审题不清），分布统计",
        "method": "analyze",
        "params": ["grading_details", "knowledge_context"],
        "required_params": ["grading_details"],
        "optional_params": ["knowledge_context"],
        "method_signature": {"grading_details": list, "knowledge_context": str},
        "example_input": {"grading_details": [{"question": "...", "earned_score": 0}]},
        "triggers": ["错因分析", "错误类型", "错误统计", "易错点"],
        "example_queries": ["分析一下这次错题的主要原因"]
    },
    "recommendation": {
        "class_name": "RecommendationAgent",
        "module": "agents.recommendation_agent",
        "category": "core",
        "description": "根据分析结果推荐个性化学习资源（视频/文档/练习题）",
        "method": "recommend",
        "params": ["analysis_result", "subject", "topics"],
        "required_params": ["analysis_result", "subject"],
        "optional_params": ["topics"],
        "method_signature": {"analysis_result": dict, "subject": str, "topics": list},
        "example_input": {"analysis_result": {"weak_points": ["导数"]}, "subject": "数学"},
        "triggers": ["推荐学习资源", "推荐视频", "学习建议", "推荐书目"],
        "example_queries": ["推荐一些学习资源"]
    },
    "supervisor": {
        "class_name": "SupervisorAgent",
        "module": "agents.supervisor",
        "category": "core",
        "description": "本节点。流程调度器，意图识别并路由到合适 Agent",
        "method": None,
        "params": [],
        "required_params": [],
        "optional_params": [],
        "method_signature": {},
        "example_input": {},
        "triggers": [],
        "example_queries": []
    },

    # ---------------- P0：智能出题 & 文档向量化 ----------------
    "question_generation": {
        "class_name": "QuestionGenerationAgent",
        "module": "agents.question_generation_agent",
        "category": "p0",
        "description": "基于 RAG 知识库 + 学生错题历史，LLM 自动生成个性化练习题（多题型/多难度）",
        "method": "generate",
        "params": ["subject", "knowledge_points", "difficulty", "count", "question_types"],
        "required_params": ["subject", "knowledge_points"],
        "optional_params": ["difficulty", "count", "question_types"],
        "method_signature": {
            "subject": str,
            "knowledge_points": str,
            "difficulty": str,
            "count": int,
            "question_types": list
        },
        "example_input": {
            "subject": "数学",
            "knowledge_points": "一元二次方程",
            "difficulty": "medium",
            "count": 3
        },
        "triggers": ["出题", "出几道", "出一些", "生成题目", "智能出题", "练习题", "变式题"],
        "example_queries": ["出一份关于供应链管理的练习题"]
    },
    "vectorization": {
        "class_name": "VectorizationAgent",
        "module": "agents.vectorization_agent",
        "category": "p0",
        "description": "解析 PDF/DOCX/TXT 文档→文本提取→FAISS 向量索引构建，支持增量更新",
        "method": "vectorize",
        "params": ["file_path", "doc_id", "category"],
        "required_params": ["file_path"],
        "optional_params": ["doc_id", "category"],
        "method_signature": {"file_path": str, "doc_id": str, "category": str},
        "example_input": {"file_path": "/uploads/教材.pdf", "category": "数学"},
        "triggers": ["向量化", "构建索引", "文档索引", "知识入库"],
        "example_queries": ["把这个 PDF 加入知识库"]
    },

    # ---------------- P1：自动批改 & 智能辅导 ----------------
    "auto_grading": {
        "class_name": "AutoGradingAgent",
        "module": "agents.auto_grading_agent",
        "category": "p1",
        "description": "批量自动批改学生提交，调用 AI 评分工作流逐份批改，生成汇总报告",
        "method": "batch_grade",
        "params": ["homework_id"],
        "required_params": ["homework_id"],
        "optional_params": [],
        "method_signature": {"homework_id": str},
        "example_input": {"homework_id": "hw_20260110_001"},
        "triggers": ["批量批改", "全班批改", "一键批改", "批量", "全班", "批全班"],
        "example_queries": ["帮我把全班作业批改了"]
    },
    "tutor": {
        "class_name": "TutorAgent",
        "module": "agents.tutor_agent",
        "category": "p1",
        "description": "上下文感知 AI 助教，读取学生完整学习档案（错题/收藏/成绩趋势），因材施教答疑",
        "method": "get_answer",
        "params": ["student_id", "question", "homework_context"],
        "required_params": ["student_id", "question"],
        "optional_params": ["homework_context"],
        "method_signature": {
            "student_id": str,
            "question": str,
            "homework_context": str
        },
        "example_input": {"student_id": "S001", "question": "这道题怎么做？"},
        "triggers": ["辅导", "答疑", "讲解", "问 AI", "不懂", "教我", "解释"],
        "example_queries": ["这道题我不太懂，能教我一下吗"]
    },

    # ---------------- P2：抄袭/画像/预警/错题练习 ----------------
    "plagiarism": {
        "class_name": "PlagiarismAgent",
        "module": "agents.plagiarism_agent",
        "category": "p2",
        "description": "文本向量化 + 余弦相似度计算，检测作业间抄袭，标记可疑提交对",
        "method": "detect",
        "params": ["homework_id", "threshold"],
        "required_params": ["homework_id"],
        "optional_params": ["threshold"],
        "method_signature": {"homework_id": str, "threshold": float},
        "example_input": {"homework_id": "hw_001", "threshold": 0.85},
        "triggers": ["查重", "抄袭检测", "抄袭", "原创性", "检测重复", "检查抄袭"],
        "example_queries": ["检查一下这次作业有没有抄袭"]
    },
    "student_profile": {
        "class_name": "StudentProfileAgent",
        "module": "agents.student_profile_agent",
        "category": "p2",
        "description": "构建多维学习画像（成绩趋势/知识点掌握/学习风格/错误模式/学习行为）",
        "method": "build_profile",
        "params": ["student_id"],
        "required_params": ["student_id"],
        "optional_params": [],
        "method_signature": {"student_id": str},
        "example_input": {"student_id": "S001"},
        "triggers": ["学生画像", "学习画像", "我的画像", "个人画像"],
        "example_queries": ["查看我的学习画像"]
    },
    "early_warning": {
        "class_name": "EarlyWarningAgent",
        "module": "agents.early_warning_agent",
        "category": "p2",
        "description": "监测 5 类学业风险信号（成绩连续下滑/作业逾期/知识点断层/错题积压/活跃度下降）",
        "method": "check_student",
        "params": ["student_id"],
        "required_params": ["student_id"],
        "optional_params": [],
        "method_signature": {"student_id": str},
        "example_input": {"student_id": "S001"},
        "triggers": ["预警", "学业风险", "学习预警", "警告", "学习有风险", "学习风险"],
        "example_queries": ["我最近学习有风险吗"]
    },
    "retry": {
        "class_name": "RetryAgent",
        "module": "agents.retry_agent",
        "category": "p2",
        "description": "基于错题本生成同知识点变式练习题，支持自适应测试（答对升难度/答错降难度）",
        "method": "generate_similar",
        "params": ["wrong_item"],
        "required_params": ["wrong_item"],
        "optional_params": [],
        "method_signature": {"wrong_item": dict},
        "example_input": {"wrong_item": {"content": "求解...", "correct_answer": "x=2"}},
        "triggers": ["错题练习", "练习错题", "变式题", "再练习", "重做", "复习错题"],
        "example_queries": ["给我出几道类似的题再练一下"]
    },

    # ---------------- P3：难度评估 ----------------
    "difficulty": {
        "class_name": "DifficultyAgent",
        "module": "agents.difficulty_agent",
        "category": "p3",
        "description": "根据学生历史表现和题目特性动态调整难度权重，确保评分公平性",
        "method": "assess",
        "params": ["questions", "student_id"],
        "required_params": ["questions"],
        "optional_params": ["student_id"],
        "method_signature": {"questions": list, "student_id": str},
        "example_input": {"questions": [{"content": "...", "type": "计算题"}]},
        "triggers": ["难度评估", "评估题目难度", "评估难度", "难度系数", "题目难度", "评估这套题", "评估这些题", "难度"],
        "example_queries": ["评估这些题目的难度"]
    },
}


# =====================================================================
# 参数自动装配：从用户 query + context 抽取 Agent 所需参数
# =====================================================================
class ParamsResolver:
    """
    参数解析器：基于规则 + LLM 兜底，从自然语言 query 中提取 Agent 所需参数

    支持提取的常见字段：
      - subject: 学科（数学/语文/英语/物理/化学/生物/历史/地理/政治）
      - grade: 年级（高三/高二/高一/初三...）
      - difficulty: 难度（easy/medium/hard 或 简单/中等/困难）
      - count: 数量（出几道题）
      - question_types: 题型（选择/填空/计算/简答）
      - file_path: 文件路径（含 / 或 \ 或 文件名）
      - student_id: 学生 ID（S开头数字）
      - homework_id: 作业 ID（hw_开头）
      - threshold: 相似度阈值（0-1）
      - question/topic/knowledge_point: 题目/主题/知识点
    """

    # 学科词典
    SUBJECT_DICT = {
        "数学": "数学", "高数": "数学", "微积分": "数学", "线代": "数学", "概率论": "数学",
        "语文": "语文", "作文": "语文", "古诗": "语文", "文言文": "语文",
        "英语": "英语", "English": "英语",
        "物理": "物理", "化学": "化学", "生物": "生物",
        "历史": "历史", "地理": "地理", "政治": "政治",
        "科学": "科学", "运筹学": "运筹学", "供应链": "供应链", "管理": "管理学"
    }
    # 年级词典
    GRADE_DICT = ["高三", "高二", "高一", "初三", "初二", "初一", "六年级", "五年级"]
    # 难度词典
    DIFFICULTY_DICT = {
        "简单": "easy", "容易": "easy", "基础": "easy", "入门": "easy",
        "中等": "medium", "普通": "medium", "一般": "medium",
        "困难": "hard", "难": "hard", "高级": "hard", "拔高": "hard", "挑战": "hard"
    }
    # 题型词典
    QUESTION_TYPE_DICT = {
        "选择": "single", "单选题": "single", "多选": "multiple",
        "填空": "fill", "计算": "calculation", "应用题": "calculation",
        "简答": "essay", "问答": "essay", "论述": "essay", "作文": "essay",
        "证明": "proof", "判断": "judge"
    }

    @classmethod
    def _extract_by_dict(cls, text: str, dictionary: Dict[str, str]) -> Optional[str]:
        """按词典最长匹配"""
        sorted_keys = sorted(dictionary.keys(), key=len, reverse=True)
        for key in sorted_keys:
            if key in text:
                return dictionary[key]
        return None

    @classmethod
    def _extract_count(cls, text: str) -> Optional[int]:
        """提取数量：'3 道'/'5题'/'两组'"""
        m = re.search(r"(\d+)\s*[个道题组份]", text)
        if m:
            try:
                n = int(m.group(1))
                return min(max(n, 1), 50)  # 限制 1-50
            except (ValueError, IndexError):
                pass
        # 中文数字
        cn_map = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5,
                  "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
        m = re.search(r"([一二两三四五六七八九十])\s*[个道题组份]", text)
        if m and m.group(1) in cn_map:
            return cn_map[m.group(1)]
        return None

    @classmethod
    def _extract_file_path(cls, text: str) -> Optional[str]:
        """提取文件路径"""
        m = re.search(r"([/\\][\w./\\\-]+\.[a-zA-Z]{2,5})", text)
        if m:
            return m.group(1)
        m = re.search(r"([\w\-]+\.(?:pdf|docx|txt|jpg|png|jpeg))", text, re.IGNORECASE)
        if m:
            return m.group(1)
        return None

    @classmethod
    def _extract_student_id(cls, text: str) -> Optional[str]:
        """提取学生 ID"""
        m = re.search(r"\b(S\d{2,6})\b", text)
        return m.group(1) if m else None

    @classmethod
    def _extract_homework_id(cls, text: str) -> Optional[str]:
        """提取作业 ID"""
        m = re.search(r"\b(hw[_-]?\w+)\b", text, re.IGNORECASE)
        return m.group(1) if m else None

    @classmethod
    def _extract_threshold(cls, text: str) -> Optional[float]:
        """提取相似度阈值"""
        m = re.search(r"阈?值?\s*([0-9.]+)|([0-9.]+)\s*阈?值?", text)
        if m:
            try:
                v = float(m.group(1) or m.group(2))
                return max(0.0, min(1.0, v))
            except (ValueError, IndexError):
                pass
        return None

    @classmethod
    def resolve(cls, query: str, agent_key: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        从 query + context 解析 Agent 所需参数

        Args:
            query: 用户原始查询
            agent_key: 目标 Agent key
            context: 上下文（context 中的字段优先级最高）

        Returns:
            解析后的参数字典
        """
        params: Dict[str, Any] = {}
        ctx = context or {}
        info = AGENT_REGISTRY.get(agent_key, {})

        # 1) 从 query 中抽取的常见字段
        extracted = {
            "subject": cls._extract_by_dict(query, cls.SUBJECT_DICT),
            "grade": cls._extract_by_dict(query, {g: g for g in cls.GRADE_DICT}),
            "difficulty": cls._extract_by_dict(query, cls.DIFFICULTY_DICT),
            "count": cls._extract_count(query),
            "file_path": cls._extract_file_path(query),
            "student_id": cls._extract_student_id(query),
            "homework_id": cls._extract_homework_id(query),
            "threshold": cls._extract_threshold(query),
        }
        # question_types（多值）
        qt_values = []
        for cn, en in cls.QUESTION_TYPE_DICT.items():
            if cn in query and en not in qt_values:
                qt_values.append(en)
        if qt_values:
            extracted["question_types"] = qt_values

        # 2) 根据 Agent 信息映射到对应参数
        for param_name in info.get("params", []):
            # 从 extracted 中查找（如 subject, file_path, student_id, homework_id）
            if param_name in extracted and extracted[param_name] is not None:
                params[param_name] = extracted[param_name]
            # knowledge_points / topics：取 query 自身作为粗略内容
            elif param_name in ("knowledge_points", "topics", "question", "homework_context", "question_content"):
                params[param_name] = query
            # student_id / homework_id / file_path：优先 extracted
            elif param_name in ("student_id", "homework_id", "file_path") and extracted.get(param_name):
                params[param_name] = extracted[param_name]
            # questions / wrong_item / grading_result：复杂结构，需 context 提供
            elif param_name in ("questions", "wrong_item", "grading_result",
                                "grading_details", "analysis_result", "student_answer",
                                "homework_content", "knowledge", "difficulty_weights"):
                if param_name in ctx:
                    params[param_name] = ctx[param_name]

        # 3) context 中的字段可补充（如 subject, student_id, homework_id, file_path）
        for key in ("subject", "student_id", "homework_id", "file_path", "questions",
                    "student_answer", "homework_content", "wrong_item", "grading_result"):
            if key in ctx and key not in params:
                params[key] = ctx[key]

        # 4) 必填校验：缺失则用占位符（避免 LLM 路由后再手工补）
        missing = []
        for req in info.get("required_params", []):
            if req not in params or params[req] in (None, "", [], {}):
                # 尝试从 context 取
                if req in ctx:
                    params[req] = ctx[req]
                else:
                    missing.append(req)
        if missing:
            params["__missing_required__"] = missing

        return params


# =====================================================================
# Supervisor Agent 主类
# =====================================================================
class SupervisorAgent:
    """
    流程调度智能体（Supervisor / Router）

    提供三种调度模式：
    1. **状态驱动（推荐）**：`route(state)` — 根据 GradingState 自动判断
    2. **意图驱动**：`decide_agent(query, context)` — 根据用户输入判断
    3. **多轮对话**：`chat_loop(query, history)` — 带历史 context 的连续对话

    使用示例：
        sup = SupervisorAgent()

        # 1) 意图路由
        decision = sup.decide_agent("帮我批改作业")
        # -> {"agent_key": "grading", "confidence": 0.92, ...}

        # 2) 自动执行
        result = sup.execute_agent("grading", **sup.resolve_params("批改数学作业", "grading"))

        # 3) 端到端
        response = sup.handle_request("出 5 道数学题", auto_execute=True)
    """

    # 状态驱动路由：state -> next_node_name
    # 注意：按流水线顺序排列，命中第一条即返回
    # 命名约定：本表直接返回 LangGraph node_name（而不是 AGENT_REGISTRY key）
    # workflow 实际节点：ingest / parse / retrieve / evaluate / plagiarism / analyze /
    #                   recommend / validate / early_warning / student_profile /
    #                   retry_plan / question_gen / tutor_advice / generate
    STATE_ROUTING_RULES = [
        # 1) 有文件路径但未 OCR -> ingest（OCR 在 ingest 节点内完成）
        (lambda s: s.get("file_path") and not s.get("ocr_result"), "ingest"),
        # 2) 已 OCR（或无文件）但未解析 -> parse
        (lambda s: not s.get("parsed_data"), "parse"),
        # 3) 已解析但未检索 -> retrieve
        (lambda s: not s.get("knowledge_data"), "retrieve"),
        # 4) 已检索但未批改 -> evaluate
        (lambda s: not s.get("grading_result"), "evaluate"),
        # 5) 已批改但未校验 -> validate
        (lambda s: not s.get("validation_result"), "validate"),
        # 6) 已校验但未预警 -> early_warning
        (lambda s: not s.get("early_warning_result"), "early_warning"),
        # 7) 已预警但未画像 -> student_profile
        (lambda s: not s.get("student_profile_result"), "student_profile"),
        # 8) 已画像但未生成再练习 -> retry_plan
        (lambda s: not s.get("retry_plan_result"), "retry_plan"),
        # 9) 已生成再练习但未出新题 -> question_gen
        (lambda s: not s.get("question_gen_result"), "question_gen"),
        # 10) 已出题但未辅导建议 -> tutor_advice
        (lambda s: not s.get("tutor_advice_result"), "tutor_advice"),
        # 11) 已辅导但未生成报告 -> generate
        (lambda s: not s.get("final_report"), "generate"),
    ]

    # AGENT_REGISTRY key -> workflow node name 的别名映射
    # 注意：ocr/parser/retrieval/grading 都被 LangGraph 节点 ingest/parse/retrieve/evaluate 包含
    AGENT_KEY_TO_NODE = {
        "ocr": "ingest",          # OCR 在 ingest 节点内完成
        "parser": "parse",
        "retrieval": "retrieve",
        "grading": "evaluate",    # 批改在 evaluate 节点内完成
        "difficulty": "evaluate", # 难度评估也在 evaluate 节点内调用
        "validation": "validate",
        "analysis": "analyze",
        "recommendation": "recommend",
        "output": "generate",
        "question_generation": "question_gen",
        "tutor": "tutor_advice",
        "retry": "retry_plan",
        "early_warning": "early_warning",
        "student_profile": "student_profile",
        "plagiarism": "plagiarism",
        "vectorization": "vectorization",  # 离线节点，无 workflow node
        "auto_grading": "auto_grading",     # 离线节点，无 workflow node
    }

    # workflow node name -> AGENT_REGISTRY key 的反向映射
    # 注意：evaluate 节点同时包含 grading 和 difficulty 调用，默认映射到 grading（更主要）
    _NODE_TO_AGENT_KEY = {v: k for k, v in AGENT_KEY_TO_NODE.items()}
    # 修正：evaluate 节点默认对应 grading（而非 difficulty）
    _NODE_TO_AGENT_KEY["evaluate"] = "grading"
    NODE_TO_AGENT_KEY = _NODE_TO_AGENT_KEY

    def __init__(self, model: Optional[str] = None, llm_timeout: int = 15):
        """初始化调度智能体"""
        self.llm_client = LLMClient()
        self.model = model or os.environ.get('SUPERVISOR_MODEL', '') or os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.llm_timeout = llm_timeout
        self._agent_cache: Dict[str, Any] = {}            # 延迟实例化 Agent
        self._conversation_history: List[Dict] = []       # 多轮对话历史
        self.params_resolver = ParamsResolver()

    # ===========================================================
    # 0) 公共：参数解析（暴露为实例方法）
    # ===========================================================
    def resolve_params(self, query: str, agent_key: str, context: Optional[Dict] = None) -> Dict:
        """解析 Agent 所需的入参（委托给 ParamsResolver）"""
        return self.params_resolver.resolve(query, agent_key, context)

    # ===========================================================
    # 1) 意图驱动路由（用户输入 -> Agent）
    # ===========================================================
    def decide_agent(self, query: str, context: Optional[Dict] = None) -> Dict:
        """
        根据用户查询内容，决策调用哪个 Agent

        Args:
            query: 用户输入的查询文本
            context: 上下文信息（可选），如 {user_role: "student", grade: "高三"}

        Returns:
            {
                "agent_key": "grading",
                "agent_class": "GradingAgent",
                "confidence": 0.92,
                "reasoning": "用户明确要求批改作业",
                "params": {"questions": [...], "student_answer": "..."},
                "decision_method": "keyword" / "llm" / "fallback"
            }
        """
        # 1) 优先用关键词快速匹配（避免 LLM 调用）
        quick = self._quick_match(query)
        if quick:
            quick["reasoning"] = f"关键词命中: {quick.get('matched_trigger', '?')}"
            quick["decision_method"] = "keyword"
            # 自动补全参数
            quick["params"] = self.resolve_params(query, quick["agent_key"], context)
            return quick

        # 2) 用 LLM 决策
        decision = self._llm_route(query, context)
        # 自动补全参数
        agent_key = decision.get("agent_key")
        if agent_key and agent_key in AGENT_REGISTRY:
            decision["params"] = self.resolve_params(query, agent_key, context)
        return decision

    def _quick_match(self, query: str) -> Optional[Dict]:
        """基于关键词的快速意图匹配（长 trigger 优先匹配）"""
        query_lower = query.lower()
        # 收集所有 (agent_key, trigger) 命中项，再按 trigger 长度倒序
        hits: List[Tuple[int, str, str, Dict]] = []  # (length, agent_key, trigger, info)
        for agent_key, info in AGENT_REGISTRY.items():
            if agent_key == "supervisor":
                continue
            for trigger in info["triggers"]:
                if trigger.lower() in query_lower:
                    hits.append((len(trigger), agent_key, trigger, info))
        if not hits:
            return None
        # 按 trigger 长度倒序：长 trigger 更具体，优先级更高
        hits.sort(key=lambda x: x[0], reverse=True)
        length, agent_key, trigger, info = hits[0]
        return {
            "agent_key": agent_key,
            "agent_class": info["class_name"],
            "confidence": min(0.95, 0.6 + length * 0.05),  # 长 trigger 置信度更高
            "matched_trigger": trigger,
            "params": {}
        }

    def _llm_route(self, query: str, context: Optional[Dict] = None) -> Dict:
        """使用 LLM 进行深度意图理解"""
        # 构造 agent 列表（描述 + triggers）
        agent_descriptions = []
        for key, info in AGENT_REGISTRY.items():
            if key == "supervisor":
                continue
            agent_descriptions.append(
                f"- {key} ({info['class_name']}): {info['description']} | 触发词: {', '.join(info['triggers'][:3])}"
            )

        system_prompt = f"""你是智能体调度器(Supervisor)。根据用户的请求，从下面的 Agent 列表中选择最合适的一个。

可用 Agent 列表：
{chr(10).join(agent_descriptions)}

严格要求：
1. 只返回 JSON 格式，不要任何解释
2. JSON 必须包含字段: agent_key, confidence(0-1), reasoning
3. 如果无法判断，返回 {{"agent_key": "unknown", "confidence": 0, "reasoning": "原因"}}
"""

        ctx_str = f"\n\n上下文信息: {json.dumps(context, ensure_ascii=False)}" if context else ""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"用户请求：{query}{ctx_str}"}
        ]

        try:
            response = self.llm_client.chat(messages, model=self.model, timeout=self.llm_timeout)
            content = response.choices[0].message.content.strip()
            # 提取 JSON
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                # 校验 agent_key 是否合法
                if result.get("agent_key") in AGENT_REGISTRY:
                    result.setdefault("confidence", 0.5)
                    result.setdefault("reasoning", "")
                    result.setdefault("params", {})
                    result["agent_class"] = AGENT_REGISTRY[result["agent_key"]]["class_name"]
                    result["decision_method"] = "llm"
                    return result
        except Exception as e:
            print(f"[SupervisorAgent] LLM routing failed: {e}")

        # 回退
        return {
            "agent_key": "unknown",
            "agent_class": "UnknownAgent",
            "confidence": 0,
            "reasoning": "无法识别用户意图",
            "params": {},
            "decision_method": "fallback"
        }

    # ===========================================================
    # 2) 状态驱动路由（GradingState -> next Agent）
    # ===========================================================
    def route(self, state: Dict) -> Dict:
        """
        根据 GradingState 当前状态决定下一步 Agent

        返回：
            {
                "agent_key": "grading",       # AGENT_REGISTRY 中的 key（向后兼容）
                "agent_class": "GradingAgent",
                "next_step": "evaluate",      # LangGraph node name（用于 workflow）
                "decision_method": "rule",
                "completed": False            # 是否已完成整个流水线
            }

        优先用规则匹配；如需 LLM 增强可调用 llm_route_state()
        """
        # 优先检查：是否已完成（注意 final_report 必须是非空字典才视为完成）
        if state.get("final_report") is not None and bool(state.get("final_report")):
            return {
                "agent_key": "output",
                "agent_class": "OutputAgent",
                "next_step": "END",
                "decision_method": "rule",
                "completed": True
            }

        for condition, node_name in self.STATE_ROUTING_RULES:
            try:
                if condition(state):
                    # 反向映射：node name -> AGENT_REGISTRY key
                    agent_key = self.NODE_TO_AGENT_KEY.get(node_name, node_name)
                    # 兼容一些无独立 Agent 的 node（如 parse/retrieve）— 用"父" Agent
                    if agent_key not in AGENT_REGISTRY:
                        agent_key = node_name
                    return {
                        "agent_key": agent_key,
                        "agent_class": AGENT_REGISTRY.get(agent_key, {}).get("class_name", "UnknownAgent"),
                        "next_step": node_name,
                        "decision_method": "rule",
                        "completed": False
                    }
            except Exception:
                continue
        # 所有规则都不匹配（理论上不应发生）
        return {"agent_key": "unknown", "next_step": None, "decision_method": "rule", "completed": False}

    # ===========================================================
    # 3) Agent 执行（实例化 + 调用 + 异常包装）
    # ===========================================================
    def _get_agent(self, agent_key: str):
        """延迟加载并缓存 Agent 实例"""
        if agent_key in self._agent_cache:
            return self._agent_cache[agent_key]
        if agent_key not in AGENT_REGISTRY:
            print(f"[SupervisorAgent] 未知 Agent: {agent_key}")
            return None

        info = AGENT_REGISTRY[agent_key]
        try:
            import importlib
            module = importlib.import_module(info["module"])
            agent_class = getattr(module, info["class_name"])
            instance = agent_class()
            self._agent_cache[agent_key] = instance
            return instance
        except Exception as e:
            print(f"[SupervisorAgent] 实例化 {info['class_name']} 失败: {e}")
            return None

    def _serialize_result(self, result: Any) -> Any:
        """
        将 Agent 返回值序列化为可 JSON 化的结构
        处理 Pydantic v1/v2 模型、dataclass、None 等
        """
        if result is None:
            return None
        # Pydantic v2
        if hasattr(result, "model_dump"):
            try:
                return result.model_dump()
            except Exception:
                pass
        # Pydantic v1
        if hasattr(result, "dict") and callable(result.dict):
            try:
                return result.dict()
            except Exception:
                pass
        # dataclass
        if hasattr(result, "__dataclass_fields__"):
            try:
                from dataclasses import asdict
                return asdict(result)
            except Exception:
                pass
        # dict / list
        if isinstance(result, (dict, list, str, int, float, bool)):
            return result
        # 其它对象：尝试 __dict__
        if hasattr(result, "__dict__"):
            try:
                return {k: v for k, v in result.__dict__.items() if not k.startswith("_")}
            except Exception:
                pass
        return str(result)

    def execute_agent(self, agent_key: str, **params) -> Dict:
        """
        根据路由决策实际调用 Agent

        Args:
            agent_key: AGENT_REGISTRY 中的 key
            **params: 调用方法所需的参数

        Returns:
            Agent 调用的结果字典
        """
        if agent_key in ("supervisor", "unknown", None, ""):
            return {"success": False, "error": f"无法执行 Agent: {agent_key}"}

        agent = self._get_agent(agent_key)
        if agent is None:
            return {"success": False, "error": f"Agent 实例化失败: {agent_key}"}

        info = AGENT_REGISTRY[agent_key]
        method_name = info["method"]
        if not method_name:
            return {"success": False, "error": f"Agent {agent_key} 未指定调用方法"}

        method = getattr(agent, method_name, None)
        if method is None:
            return {"success": False, "error": f"Agent {info['class_name']} 没有方法 {method_name}"}

        # 过滤掉内部字段（__missing_required__ 等）
        clean_params = {k: v for k, v in params.items() if not k.startswith("__")}

        try:
            raw_result = method(**clean_params)
            result = self._serialize_result(raw_result)
            return {
                "success": True,
                "agent_key": agent_key,
                "agent_class": info["class_name"],
                "method": method_name,
                "result": result,
                "called_at": datetime.now().isoformat(timespec="seconds")
            }
        except TypeError as e:
            # 参数不匹配：尝试仅传必要参数
            return {
                "success": False,
                "agent_key": agent_key,
                "agent_class": info["class_name"],
                "method": method_name,
                "error": f"参数不匹配: {e}",
                "hint": f"方法签名: {info.get('method_signature', {})}"
            }
        except Exception as e:
            return {
                "success": False,
                "agent_key": agent_key,
                "agent_class": info["class_name"],
                "method": method_name,
                "error": str(e),
                "traceback": traceback.format_exc()[:500]
            }

    async def execute_agent_async(self, agent_key: str, **params) -> Dict:
        """
        异步执行 Agent：先尝试 asyncio.to_thread，捕获同步 Agent 阻塞主线程
        """
        return await asyncio.to_thread(self.execute_agent, agent_key, **params)

    # ===========================================================
    # 4) 一站式：用户请求 -> 完整执行
    # ===========================================================
    def handle_request(self, query: str, context: Optional[Dict] = None,
                       auto_execute: bool = False) -> Dict:
        """
        端到端入口：分析用户意图 -> 返回路由决策（可选自动执行）

        Args:
            query: 用户查询
            context: 上下文
            auto_execute: 是否自动执行路由到的 Agent

        Returns:
            包含决策信息和（可选的）执行结果
        """
        decision = self.decide_agent(query, context)
        response = {
            "query": query,
            "decision": decision,
            "timestamp": datetime.now().isoformat(timespec="seconds")
        }
        if auto_execute and decision.get("agent_key") not in ("unknown", "supervisor", None, ""):
            params = {**decision.get("params", {})}
            if context:
                for k, v in context.items():
                    if k not in params:
                        params[k] = v
            execution = self.execute_agent(decision["agent_key"], **params)
            response["execution"] = execution
        return response

    # ===========================================================
    # 5) 多轮对话（chat_loop）：集成历史 context
    # ===========================================================
    def chat_loop(self, query: str, history: Optional[List[Dict]] = None,
                  auto_execute: bool = False) -> Dict:
        """
        多轮对话入口：根据历史 context 决策 + 执行

        Args:
            query: 当前用户输入
            history: 历史消息列表（OpenAI Chat 格式 [{"role": "user/assistant", "content": "..."}]）
            auto_execute: 是否自动执行

        Returns:
            {
                "query": "...",
                "decision": {...},
                "execution": {...} (可选),
                "history": [...]   # 更新后的历史
            }
        """
        # 1) 合并历史
        if history is not None:
            self._conversation_history = list(history)

        # 2) 从历史中抽取 context（如 student_id, subject, file_path）
        ctx = self._extract_context_from_history(self._conversation_history)
        # 3) 当前 query
        ctx["__current_query__"] = query

        # 4) 决策 + 可选执行
        result = self.handle_request(query, context=ctx, auto_execute=auto_execute)

        # 5) 更新历史
        self._conversation_history.append({"role": "user", "content": query})
        if auto_execute and result.get("execution", {}).get("success"):
            answer = self._format_execution_as_answer(result)
            self._conversation_history.append({"role": "assistant", "content": answer})
        else:
            self._conversation_history.append({
                "role": "assistant",
                "content": f"已识别需求：{result['decision'].get('agent_key', 'unknown')}（{result['decision'].get('reasoning', '')}）"
            })

        result["history"] = self._conversation_history
        return result

    def _extract_context_from_history(self, history: List[Dict]) -> Dict:
        """从历史消息中提取 context（student_id, subject 等）"""
        ctx: Dict[str, Any] = {}
        for msg in history:
            content = msg.get("content", "")
            if not isinstance(content, str):
                continue
            # 复用 ParamsResolver 的抽取能力
            sid = ParamsResolver._extract_student_id(content)
            if sid and "student_id" not in ctx:
                ctx["student_id"] = sid
            hid = ParamsResolver._extract_homework_id(content)
            if hid and "homework_id" not in ctx:
                ctx["homework_id"] = hid
            fp = ParamsResolver._extract_file_path(content)
            if fp and "file_path" not in ctx:
                ctx["file_path"] = fp
            subj = ParamsResolver._extract_by_dict(content, ParamsResolver.SUBJECT_DICT)
            if subj and "subject" not in ctx:
                ctx["subject"] = subj
        return ctx

    def _format_execution_as_answer(self, result: Dict) -> str:
        """将执行结果格式化为自然语言回答"""
        exec_res = result.get("execution", {})
        if not exec_res.get("success"):
            return f"执行失败：{exec_res.get('error', '未知错误')}"
        data = exec_res.get("result", {})
        agent = exec_res.get("agent_class", "")
        # 简单 JSON 化
        try:
            data_str = json.dumps(data, ensure_ascii=False)[:500]
        except Exception:
            data_str = str(data)[:500]
        return f"已通过 {agent} 完成。结果：{data_str}"

    def clear_history(self) -> None:
        """清空对话历史"""
        self._conversation_history = []

    # ===========================================================
    # 6) 向后兼容：原 decide_next_step
    # ===========================================================
    def decide_next_step(self, state: dict) -> dict:
        """
        兼容旧 API：根据状态决定下一步

        返回：{"next_agent": "中文名", "tool_name": "agent_key"}
        """
        route_decision = self.route(state)
        agent_key = route_decision.get("agent_key", "unknown")
        if agent_key == "unknown" or route_decision.get("completed"):
            return {"next_agent": "完成", "tool_name": "END"}

        info = AGENT_REGISTRY.get(agent_key, {})
        return {
            "next_agent": info.get("description", agent_key)[:20],
            "tool_name": agent_key
        }

    # ===========================================================
    # 7) 工具方法
    # ===========================================================
    def list_agents(self, category: Optional[str] = None) -> List[Dict]:
        """列出所有可用 Agent（支持按 category 过滤）"""
        items = []
        for key, info in AGENT_REGISTRY.items():
            if category and info["category"] != category:
                continue
            items.append({
                "key": key,
                "class": info["class_name"],
                "category": info["category"],
                "description": info["description"],
                "triggers": info["triggers"]
            })
        return items

    def get_agent_info(self, agent_key: str) -> Optional[Dict]:
        """获取某个 Agent 的详细信息"""
        if agent_key not in AGENT_REGISTRY:
            return None
        return {"key": agent_key, **AGENT_REGISTRY[agent_key]}

    def export_schema(self) -> Dict:
        """
        导出整个 Supervisor 的元信息（供前端 / API 文档使用）

        Returns:
            {
                "total": 18,
                "categories": {"core": 9, "p0": 2, "p1": 2, "p2": 4, "p3": 1},
                "agents": [...]
            }
        """
        categories_count: Dict[str, int] = {}
        agents_info = []
        for key, info in AGENT_REGISTRY.items():
            cat = info["category"]
            categories_count[cat] = categories_count.get(cat, 0) + 1
            agents_info.append({
                "key": key,
                "class": info["class_name"],
                "category": cat,
                "description": info["description"],
                "method": info["method"],
                "params": info["params"],
                "required_params": info.get("required_params", []),
                "optional_params": info.get("optional_params", []),
                "triggers": info["triggers"]
            })
        return {
            "total": len(AGENT_REGISTRY),
            "categories": categories_count,
            "agents": agents_info,
            "model": self.model,
            "llm_timeout": self.llm_timeout
        }

    def health_check(self) -> Dict:
        """
        健康检查：验证所有 Agent 是否可正常实例化

        Returns:
            {
                "total": 18,
                "healthy": 17,
                "unhealthy": 1,
                "details": [{"agent_key": "...", "status": "ok/failed", "error": "..."}]
            }
        """
        details = []
        healthy = 0
        for key, info in AGENT_REGISTRY.items():
            if key == "supervisor":
                continue
            try:
                agent = self._get_agent(key)
                if agent is None:
                    details.append({"agent_key": key, "status": "failed", "error": "实例化失败"})
                else:
                    details.append({"agent_key": key, "status": "ok", "class": info["class_name"]})
                    healthy += 1
            except Exception as e:
                details.append({"agent_key": key, "status": "failed", "error": str(e)})
        return {
            "total": len(AGENT_REGISTRY) - 1,
            "healthy": healthy,
            "unhealthy": (len(AGENT_REGISTRY) - 1) - healthy,
            "details": details
        }

    def clear_cache(self) -> None:
        """清空 Agent 缓存（用于热重载）"""
        self._agent_cache.clear()


# ==================== 补全缺失的 Agent ====================
# 经查，agents/__init__.py 已导出全部 18 个 Agent。
# 本文件作为 Supervisor 的中央注册表，已包含全部 18 个 Agent（含 9 个扩展 Agent）。
# 任何新 Agent 加入时，只需在 AGENT_REGISTRY 中补充一项即可。
# 已覆盖 Agent 清单（18/18）：
#   ✅ OCR (core)        ✅ Vectorization (p0)
#   ✅ Parser (core)     ✅ QuestionGeneration (p0)
#   ✅ Retrieval (core)  ✅ AutoGrading (p1)
#   ✅ Grading (core)    ✅ Tutor (p1)
#   ✅ Validation (core) ✅ Plagiarism (p2)
#   ✅ Output (core)     ✅ StudentProfile (p2)
#   ✅ Analysis (core)   ✅ EarlyWarning (p2)
#   ✅ Recommendation    ✅ Retry (p2)
#   ✅ Supervisor (core) ✅ Difficulty (p3)
#
# ==================== 增强特性（V1.1）====================
# 1. AGENT_REGISTRY 每个条目新增字段：
#    - required_params / optional_params
#    - method_signature（参数名+类型）
#    - example_input（调用样例）
# 2. 新增 ParamsResolver 类：自动从 query 中抽取参数
# 3. execute_agent 增强：Pydantic/dataclass 序列化、参数过滤、TypeError 友好提示
# 4. 新增 execute_agent_async：异步执行（asyncio.to_thread 包装）
# 5. 新增 chat_loop：多轮对话，自动从历史中提取 context
# 6. 新增 export_schema：导出元信息（供前端/API 文档）
# 7. 新增 health_check：批量验证所有 Agent 可用性


if __name__ == "__main__":
    # 简单自测
    sup = SupervisorAgent()

    print("=" * 60)
    print("📋 可用 Agent 列表（按分类）")
    print("=" * 60)
    for cat in ["core", "p0", "p1", "p2", "p3"]:
        agents = sup.list_agents(category=cat)
        print(f"\n[{cat.upper()}] ({len(agents)} 个)")
        for a in agents:
            print(f"  - {a['key']:25s} {a['class']:30s} 触发词: {', '.join(a['triggers'][:2])}")

    print("\n" + "=" * 60)
    print("🧪 路由测试")
    print("=" * 60)
    test_queries = [
        "帮我批改这份作业",
        "我想练习错题",
        "出几道供应链的题",
        "检查抄袭情况",
        "我的学习画像",
        "出一份关于数学的 5 道中等难度的练习题",
        "辅导我学习高数",
        "评估这套题的难度",
    ]
    for q in test_queries:
        result = sup.decide_agent(q)
        params = result.get("params", {})
        print(f"\n  查询: {q}")
        print(f"  → Agent: {result['agent_key']:25s} 置信度: {result.get('confidence', 0):.2f}")
        print(f"  方式: {result.get('decision_method', '?')}, 理由: {result.get('reasoning', '')}")
        if params:
            param_preview = {k: v if not isinstance(v, (dict, list)) else f"<{type(v).__name__}>"
                            for k, v in params.items() if not k.startswith("__")}
            print(f"  解析参数: {param_preview}")

    print("\n" + "=" * 60)
    print("🔁 状态路由测试")
    print("=" * 60)
    states = [
        {"file_path": "/tmp/x.pdf"},
        {"file_path": "/tmp/x.pdf", "ocr_result": {"text": "..."}, "parsed_data": None},
        {"parsed_data": {"questions": []}, "knowledge_data": None},
        {"knowledge_data": "...", "grading_result": None},
        {"final_report": {"summary": "..."}},
    ]
    for s in states:
        route = sup.route(s)
        print(f"\n  状态: {list(s.keys())}")
        print(f"  → 下一步: {route.get('next_step', '?')} (完成: {route.get('completed', False)})")

    print("\n" + "=" * 60)
    print("🔧 参数解析测试")
    print("=" * 60)
    param_tests = [
        ("出 5 道数学中等难度的题", "question_generation"),
        ("辅导 S001 学习", "tutor"),
        ("识别 /uploads/hw1.pdf", "ocr"),
        ("批改 hw_001 的作业", "auto_grading"),
    ]
    for q, agent in param_tests:
        p = sup.resolve_params(q, agent)
        clean = {k: v for k, v in p.items() if not k.startswith("__")}
        print(f"\n  query: {q}")
        print(f"  agent: {agent}")
        print(f"  params: {clean}")

    print("\n" + "=" * 60)
    print("🏥 健康检查（仅抽查 core 类）")
    print("=" * 60)
    health = sup.health_check()
    print(f"  总数: {health['total']}, 健康: {health['healthy']}, 异常: {health['unhealthy']}")
    for d in health["details"][:5]:
        print(f"  - {d['agent_key']:25s} {d['status']:8s} {d.get('error', d.get('class', ''))}")
