"""
智能难度评估智能体模块

根据学生历史表现和题目特性，动态调整题目难度权重，
确保评分公平——同等错误在不同难度下扣分不同，避免"一刀切"。
"""

import os
from typing import List, Dict, Optional
from collections import defaultdict
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.data_store import data_store


class QuestionDifficulty(BaseModel):
    """题目难度评估结果"""
    question_id: str = Field(description="题目ID")
    base_difficulty: str = Field(description="基础难度：easy/medium/hard")
    adjusted_difficulty: str = Field(description="调整后难度")
    weight: float = Field(description="题目权重（用于计算加权分）")
    student_mastery: float = Field(description="学生对该知识点的掌握度估计")
    difficulty_score: float = Field(description="难度分数（1-10）")


class DifficultyReport(BaseModel):
    """难度评估报告"""
    student_id: str = Field(description="学生ID")
    student_name: str = Field(description="学生姓名")
    homework_id: str = Field(description="作业ID")
    overall_difficulty: float = Field(description="整体难度分数")
    question_difficulties: List[QuestionDifficulty] = Field(description="各题难度评估")
    weight_adjustments: Dict[str, str] = Field(description="权重调整说明")


class DifficultyAgent:
    """
    智能难度评估智能体 (P3 优先级)

    核心能力：
    - 根据题目类型和内容评估基础难度
    - 结合学生历史掌握度动态调整
    - 计算加权分数权重
    - 确保不同难度下的评分公平性

    核心逻辑：同一道题，对于掌握度高的学生权重正常，
    对于掌握度低的学生可以适当降低扣分力度（鼓励效应），
    同时标注该知识点的实际难度供教师参考。
    """

    def __init__(self):
        self.llm_client = LLMClient()
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('DIFFICULTY_MODEL', _default)

        # 题型基础难度映射
        self.type_difficulty = {
            "single": {"base": 3, "label": "easy"},
            "fill": {"base": 4, "label": "easy"},
            "multiple": {"base": 5, "label": "medium"},
            "calculation": {"base": 6, "label": "medium"},
            "essay": {"base": 7, "label": "medium"},
            "proof": {"base": 8, "label": "hard"},
            "comprehensive": {"base": 9, "label": "hard"}
        }

    def assess(self, questions: List[Dict], student_id: str = None) -> Dict:
        """
        评估题目难度并计算权重

        Args:
            questions: 题目列表
            student_id: 学生ID（可选，用于个性化调整）

        Returns:
            难度评估报告
        """
        # 获取学生历史数据
        student_mastery = {}
        if student_id:
            student_mastery = self._get_student_mastery(student_id)

        question_difficulties = []
        total_difficulty = 0

        for q in questions:
            q_id = q.get("question_id", q.get("id", ""))
            q_type = q.get("type", "calculation")
            q_content = q.get("content", "")

            # 基础难度
            base = self._assess_base_difficulty(q_type, q_content)
            base_label = base["label"]
            base_score = base["score"]

            # 查找学生对该题知识点的掌握度
            mastery = self._estimate_mastery(q_content, student_mastery)

            # 动态调整难度
            adjusted = self._adjust_difficulty(base_score, mastery)
            adjusted_label = adjusted["label"]

            # 计算权重
            weight = self._calculate_weight(base_score, mastery)

            question_difficulties.append(QuestionDifficulty(
                question_id=str(q_id),
                base_difficulty=base_label,
                adjusted_difficulty=adjusted_label,
                weight=round(weight, 2),
                student_mastery=round(mastery, 2),
                difficulty_score=base_score
            ))

            total_difficulty += base_score * weight

        overall = round(total_difficulty / max(len(questions), 1), 2)

        report = {
            "student_id": student_id or "anonymous",
            "student_name": self._get_student_name(student_id) if student_id else "匿名",
            "homework_id": "",
            "overall_difficulty": overall,
            "question_difficulties": [qd.dict() for qd in question_difficulties],
            "weight_adjustments": {
                "rule": "对于学生掌握度低的知识点，评分权重适当降低（鼓励效应）；对于掌握度高的知识点，权重略微提高（严格标准）",
                "easy_range": "0.8 - 1.0",
                "medium_range": "0.9 - 1.1",
                "hard_range": "1.0 - 1.3"
            }
        }

        return {
            "success": True,
            "data": report,
            "assessed_at": "difficulty_agent"
        }

    def _assess_base_difficulty(self, q_type: str, q_content: str) -> Dict:
        """评估题目基础难度"""
        # 基于题型的基础难度
        type_info = self.type_difficulty.get(q_type, {"base": 5, "label": "medium"})

        score = type_info["base"]

        # 基于内容长度微调
        content_len = len(q_content)
        if content_len > 200:
            score += 1
        elif content_len > 100:
            score += 0.5

        # 检测关键词微调
        hard_keywords = ["证明", "推导", "综合分析", "论述", "设计"]
        easy_keywords = ["定义", "填空", "选择", "判断"]

        for kw in hard_keywords:
            if kw in q_content:
                score += 1
                break

        for kw in easy_keywords:
            if kw in q_content:
                score -= 0.5
                break

        score = max(1, min(10, score))

        if score <= 3:
            label = "easy"
        elif score <= 6:
            label = "medium"
        else:
            label = "hard"

        return {"score": score, "label": label}

    def _get_student_mastery(self, student_id: str) -> Dict[str, float]:
        """获取学生对各知识点的掌握度"""
        mastery = {}

        # 从错题本分析
        wrong_items = data_store.get_wrong_book_items(student_id)
        error_counts = defaultdict(int)
        for item in wrong_items:
            content = item.get("question_content", "")
            # 简化：提取关键词作为知识点
            keywords = self._extract_keywords(content)
            for kw in keywords:
                error_counts[kw] += 1

        # 从正确提交分析
        submissions = data_store.get_student_submissions(student_id)
        correct_counts = defaultdict(int)
        for sub in submissions:
            if sub.get("status") == "graded":
                if sub["score"] / max(sub.get("max_score", 1), 1) >= 0.7:
                    # 得分率>=70%算掌握
                    correct_counts["整体"] += 1

        # 计算掌握度
        for kw, err_count in error_counts.items():
            mastery[kw] = max(0.0, 1.0 - (err_count / 5))

        return mastery

    def _extract_keywords(self, text: str) -> List[str]:
        """从文本提取关键词（简化版）"""
        keywords = []
        common_terms = ["导数", "积分", "定律", "定理", "公式", "定义",
                       "函数", "方程", "计算", "证明", "应用", "实验"]
        for term in common_terms:
            if term in text:
                keywords.append(term)
        return keywords if keywords else ["基础知识"]

    def _estimate_mastery(self, content: str, student_mastery: Dict[str, float]) -> float:
        """估计学生对某题知识点的掌握度"""
        keywords = self._extract_keywords(content)
        if not keywords or not student_mastery:
            return 0.5  # 默认中等掌握度

        scores = []
        for kw in keywords:
            if kw in student_mastery:
                scores.append(student_mastery[kw])

        return sum(scores) / len(scores) if scores else 0.5

    def _adjust_difficulty(self, base_score: float, mastery: float) -> Dict:
        """根据学生掌握度调整难度"""
        if mastery >= 0.8:
            # 高掌握度 → 难度不变或略微降低
            adjusted = max(base_score - 0.5, 1)
        elif mastery >= 0.6:
            # 中等掌握度 → 难度不变
            adjusted = base_score
        else:
            # 低掌握度 → 难度感知更高
            adjusted = min(base_score + 1, 10)

        if adjusted <= 3:
            label = "easy"
        elif adjusted <= 6:
            label = "medium"
        else:
            label = "hard"

        return {"score": adjusted, "label": label}

    def _calculate_weight(self, difficulty_score: float, mastery: float) -> float:
        """
        计算题目权重

        核心设计思想：
        - 基础题（难度低）：权重 0.8-1.0，减少死记硬背的分数占比
        - 提高题（难度高、掌握度低）：权重可适度降低至 0.8，鼓励尝试
        - 难题（掌握度高）：权重 1.0-1.2，严格要求
        """
        base_weight = 1.0

        # 难度调整
        if difficulty_score <= 3:
            # 基础题略微降低权重
            base_weight = 0.85
        elif difficulty_score >= 7:
            if mastery < 0.5:
                # 难题 + 低掌握度 → 降低权重（鼓励尝试）
                base_weight = 0.85
            else:
                # 难题 + 高掌握度 → 提高权重（严格要求）
                base_weight = 1.1

        return base_weight

    def _get_student_name(self, student_id: str) -> str:
        """获取学生姓名"""
        user = data_store.users.get(student_id)
        return user.username if user else student_id

    def calculate_weighted_score(self, questions: List[Dict],
                                  earned_scores: Dict[str, int],
                                  student_id: str = None) -> Dict:
        """
        计算加权得分

        Args:
            questions: 题目列表
            earned_scores: 每题得分 {question_id: earned_score}
            student_id: 学生ID

        Returns:
            加权得分结果
        """
        difficulty_result = self.assess(questions, student_id)
        difficulties = difficulty_result["data"]["question_difficulties"]

        raw_total = 0
        weighted_total = 0
        max_raw = 0
        max_weighted = 0

        for i, q in enumerate(questions):
            q_id = q.get("question_id", q.get("id", ""))
            q_score = q.get("score", 10)
            earned = earned_scores.get(str(q_id), 0)

            weight = difficulties[i]["weight"] if i < len(difficulties) else 1.0

            raw_total += earned
            weighted_total += earned * weight
            max_raw += q_score
            max_weighted += q_score * weight

        raw_rate = round(raw_total / max(max_raw, 1) * 100, 1)
        weighted_rate = round(weighted_total / max(max_weighted, 1) * 100, 1)

        return {
            "success": True,
            "data": {
                "raw_score": raw_total,
                "raw_max": max_raw,
                "raw_rate": raw_rate,
                "weighted_score": round(weighted_total, 1),
                "weighted_max": round(max_weighted, 1),
                "weighted_rate": weighted_rate,
                "adjustment": round(weighted_rate - raw_rate, 1),
                "interpretation": "加权分 > 原始分" if weighted_rate > raw_rate else "加权分 <= 原始分"
            }
        }
