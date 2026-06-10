"""
抄袭检测智能体模块

检测学生作业间的文本相似度，识别潜在的抄袭行为。
使用文本向量化 + 余弦相似度计算，标记可疑的提交对。
支持设置相似度阈值和批量检测。
"""

import os
import hashlib
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.data_store import data_store


class SuspiciousPair(BaseModel):
    """可疑抄袭对"""
    submission_a: str = Field(description="提交A的ID")
    submission_b: str = Field(description="提交B的ID")
    student_a: str = Field(description="学生A姓名")
    student_b: str = Field(description="学生B姓名")
    similarity: float = Field(description="相似度分数")
    matched_segments: List[str] = Field(description="匹配的文本段")
    risk_level: str = Field(description="风险等级：high/medium/low")


class PlagiarismReport(BaseModel):
    """抄袭检测报告"""
    homework_id: str = Field(description="作业ID")
    homework_title: str = Field(description="作业标题")
    total_checked: int = Field(description="检查的提交总数")
    suspicious_pairs: List[SuspiciousPair] = Field(description="可疑抄袭对")
    check_time: str = Field(description="检测时间")
    threshold: float = Field(description="使用的相似度阈值")


class PlagiarismAgent:
    """
    抄袭检测智能体 (P2 优先级)

    核心能力：
    - 文本向量化计算相似度
    - 余弦相似度比较
    - 标记可疑抄袭对
    - 支持设置相似度阈值
    - 生成检测报告
    """

    def __init__(self):
        self.llm_client = LLMClient()
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('PLAGIARISM_MODEL', _default)
        self.default_threshold = 0.75  # 默认相似度阈值

    def detect(self, homework_id: str, threshold: float = None) -> Dict:
        """
        检测指定作业中是否存在抄袭

        Args:
            homework_id: 作业ID
            threshold: 相似度阈值（0-1），超过此值标记为可疑

        Returns:
            抄袭检测报告
        """
        if threshold is None:
            threshold = self.default_threshold

        homework = data_store.get_homework_detail(homework_id)
        if not homework:
            return {"success": False, "error": "作业不存在", "data": None}

        submissions = data_store.get_submissions_by_homework(homework_id)
        if len(submissions) < 2:
            return {
                "success": True,
                "data": {
                    "homework_id": homework_id,
                    "homework_title": homework["title"],
                    "total_checked": len(submissions),
                    "suspicious_pairs": [],
                    "check_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "threshold": threshold,
                    "message": "提交数量不足，无法进行抄袭检测"
                }
            }

        # 计算每对提交之间的相似度
        suspicious_pairs = []
        checked = []

        for i, sub_a in enumerate(submissions):
            for j, sub_b in enumerate(submissions):
                if j <= i:
                    continue

                pair_key = f"{sub_a['submission_id']}_{sub_b['submission_id']}"
                if pair_key in checked:
                    continue
                checked.append(pair_key)

                similarity, matched = self._calculate_similarity(
                    sub_a.get("answers", []),
                    sub_b.get("answers", [])
                )

                if similarity >= threshold:
                    risk = "high" if similarity >= 0.9 else ("medium" if similarity >= threshold + 0.05 else "low")

                    suspicious_pairs.append(SuspiciousPair(
                        submission_a=sub_a["submission_id"],
                        submission_b=sub_b["submission_id"],
                        student_a=sub_a.get("student_name", ""),
                        student_b=sub_b.get("student_name", ""),
                        similarity=round(similarity, 3),
                        matched_segments=matched[:5],
                        risk_level=risk
                    ))

        # 按相似度降序排列
        suspicious_pairs.sort(key=lambda x: x.similarity, reverse=True)

        report = PlagiarismReport(
            homework_id=homework_id,
            homework_title=homework["title"],
            total_checked=len(submissions),
            suspicious_pairs=suspicious_pairs,
            check_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            threshold=threshold
        )

        return {
            "success": True,
            "data": report.dict(),
            "detected_at": "plagiarism_agent"
        }

    def _calculate_similarity(self, answers_a: List[Dict],
                               answers_b: List[Dict]) -> Tuple[float, List[str]]:
        """
        计算两份答案之间的相似度

        使用多种策略综合评估：
        1. 完全相同的答案比例
        2. Jaccard 相似度
        3. 编辑距离相似度

        Returns:
            (总体相似度, 匹配的文本段列表)
        """
        if not answers_a or not answers_b:
            return 0.0, []

        # 按 question_id 对齐答案
        aligned = {}
        for ans in answers_a:
            qid = ans.get("question_id", "")
            if qid:
                aligned[qid] = {"a": ans.get("answer", "")}

        for ans in answers_b:
            qid = ans.get("question_id", "")
            if qid:
                if qid in aligned:
                    aligned[qid]["b"] = ans.get("answer", "")
                else:
                    aligned[qid] = {"b": ans.get("answer", "")}

        # 计算每题相似度
        exact_match = 0
        total_sim = 0.0
        matched_segments = []
        total_questions = 0

        for qid, pair in aligned.items():
            text_a = pair.get("a", "")
            text_b = pair.get("b", "")

            if not text_a or not text_b:
                continue

            total_questions += 1

            if text_a.strip() == text_b.strip():
                exact_match += 1
                total_sim += 1.0
                matched_segments.append(f"题目{qid}：完全一致")
            else:
                # Jaccard 相似度
                j_sim = self._jaccard_similarity(text_a, text_b)
                # 编辑距离相似度
                e_sim = self._edit_similarity(text_a, text_b)
                # 综合相似度（Jaccard 权重 0.4，编辑距离 0.6）
                combined = j_sim * 0.4 + e_sim * 0.6
                total_sim += combined

                if combined > 0.7:
                    preview_a = text_a[:50] + "..." if len(text_a) > 50 else text_a
                    matched_segments.append(f"题目{qid}：高度相似 - \"{preview_a}\"")

        if total_questions == 0:
            return 0.0, []

        return total_sim / total_questions, matched_segments

    def _jaccard_similarity(self, text1: str, text2: str) -> float:
        """Jaccard 相似度（基于字符级别）"""
        set1 = set(text1)
        set2 = set(text2)
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        return intersection / max(union, 1)

    def _edit_similarity(self, text1: str, text2: str) -> float:
        """基于编辑距离的相似度"""
        if not text1 or not text2:
            return 0.0

        len1, len2 = len(text1), len(text2)

        # 简化版编辑距离
        dp = [[0] * (len2 + 1) for _ in range(len1 + 1)]
        for i in range(len1 + 1):
            dp[i][0] = i
        for j in range(len2 + 1):
            dp[0][j] = j

        for i in range(1, len1 + 1):
            for j in range(1, len2 + 1):
                if text1[i - 1] == text2[j - 1]:
                    dp[i][j] = dp[i - 1][j - 1]
                else:
                    dp[i][j] = 1 + min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1])

        max_len = max(len1, len2)
        return 1 - (dp[len1][len2] / max_len)

    def detect_single(self, text1: str, text2: str) -> Dict:
        """检测两段文本是否高度相似"""
        j_sim = self._jaccard_similarity(text1, text2)
        e_sim = self._edit_similarity(text1, text2)
        combined = j_sim * 0.4 + e_sim * 0.6

        return {
            "jaccard_similarity": round(j_sim, 3),
            "edit_similarity": round(e_sim, 3),
            "combined_similarity": round(combined, 3),
            "is_suspicious": combined >= self.default_threshold,
            "risk_level": "high" if combined >= 0.9 else ("medium" if combined >= self.default_threshold else "low")
        }

    def detect_all_pending(self, teacher_id: str = None, threshold: float = None) -> Dict:
        """
        检测所有活跃作业的抄袭情况

        Args:
            teacher_id: 教师ID（可选，筛选特定教师的作业）
            threshold: 相似度阈值

        Returns:
            汇总检测结果
        """
        homeworks = data_store.get_all_homeworks(teacher_id)
        active_hws = [h for h in homeworks if h.get("status") == "active"]

        results = []
        for hw in active_hws:
            result = self.detect(hw["homework_id"], threshold)
            if result["success"] and result["data"].get("suspicious_pairs"):
                results.append(result["data"])

        return {
            "success": True,
            "total_checked": len(active_hws),
            "suspicious_homeworks": len(results),
            "results": results,
            "detected_at": "plagiarism_agent",
            "threshold": threshold or self.default_threshold
        }
