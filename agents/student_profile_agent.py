"""
学生画像智能体模块

构建学生多维学习画像，综合分析学生的：成绩趋势、知识点掌握度、
学习风格、错误模式、学习行为等维度。画像数据可被其他 Agent 消费。
"""

import os
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from collections import defaultdict
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.data_store import data_store


class SubjectMastery(BaseModel):
    """学科掌握度"""
    subject: str = Field(description="学科名称")
    score: float = Field(description="综合得分率")
    homework_count: int = Field(description="作业数量")
    trend: str = Field(description="趋势：rising/stable/falling")
    strength_areas: List[str] = Field(description="强项领域")
    weak_areas: List[str] = Field(description="弱项领域")


class ComprehensiveProfile(BaseModel):
    """综合学生画像"""
    student_id: str = Field(description="学生ID")
    student_name: str = Field(description="学生姓名")
    class_name: str = Field(description="班级")

    # 成绩维度
    overall_avg_score: float = Field(description="综合平均分")
    overall_trend: str = Field(description="综合趋势")
    subject_mastery: List[SubjectMastery] = Field(description="各科掌握度")

    # 错误维度
    error_types: Dict[str, int] = Field(description="错误类型分布")
    most_common_error: str = Field(description="最常见错误类型")

    # 行为维度
    total_homeworks: int = Field(description="完成作业总数")
    submission_punctuality: float = Field(description="按时提交率")
    wrong_book_items: int = Field(description="错题本条目数")
    reviewed_wrong_items: int = Field(description="已复习错题数")
    collection_count: int = Field(description="收藏知识点数")

    # 学习风格推断
    learning_pace: str = Field(description="学习节奏：fast/moderate/slow")
    preferred_question_type: str = Field(description="擅长题型")

    # 风险预警
    risk_level: str = Field(description="学业风险等级：low/medium/high")
    risk_reasons: List[str] = Field(description="风险原因")


class StudentProfileAgent:
    """
    学生画像智能体 (P2 优先级)

    构建并维护学生的多维学习画像，为其他智能体（Tutor、预警、推荐）提供数据基础。
    综合分析：作业成绩历史、错题模式、提交行为、知识点掌握度等。
    """

    def __init__(self):
        self.llm_client = LLMClient()
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('STUDENT_PROFILE_MODEL', _default)
        self.profiles: Dict[str, ComprehensiveProfile] = {}

    def build_profile(self, student_id: str) -> Dict:
        """
        构建学生综合学习画像

        Args:
            student_id: 学生ID

        Returns:
            学生画像字典
        """
        user = data_store.users.get(student_id)
        if not user:
            return {"success": False, "error": "学生不存在", "data": None}

        # 收集所有提交记录
        submissions = data_store.get_student_submissions(student_id)

        # 维度1：按学科统计成绩
        subject_data = defaultdict(lambda: {
            "scores": [], "homeworks": [], "trend_scores": []
        })

        for sub in submissions:
            subject = sub.get("subject", "未知")
            if sub.get("status") == "graded" and sub.get("max_score", 0) > 0:
                rate = sub["score"] / sub["max_score"] * 100
                subject_data[subject]["scores"].append(rate)
                subject_data[subject]["homeworks"].append(sub)

            # 按时间排序求趋势
            subject_data[subject]["trend_scores"].append({
                "time": sub.get("submission_time", ""),
                "score_rate": sub["score"] / max(sub.get("max_score", 1), 1) * 100
            })

        # 构建学科掌握度
        subject_mastery = []
        for subj, data in subject_data.items():
            if not data["scores"]:
                continue

            avg = round(sum(data["scores"]) / len(data["scores"]), 1)

            # 判断趋势
            trend_scores = sorted(data["trend_scores"], key=lambda x: x["time"])
            trend = "stable"
            if len(trend_scores) >= 3:
                first_avg = sum(s["score_rate"] for s in trend_scores[:2]) / 2
                last_avg = sum(s["score_rate"] for s in trend_scores[-2:]) / 2
                if last_avg > first_avg + 5:
                    trend = "rising"
                elif last_avg < first_avg - 5:
                    trend = "falling"

            subject_mastery.append(SubjectMastery(
                subject=subj,
                score=avg,
                homework_count=len(data["homeworks"]),
                trend=trend,
                strength_areas=[],
                weak_areas=[]
            ))

        # 维度2：错误类型分析
        wrong_items = data_store.get_wrong_book_items(student_id)
        error_types = defaultdict(int)
        for item in wrong_items:
            et = item.get("error_type", "其他错误")
            error_types[et] += 1

        most_common = max(error_types.items(), key=lambda x: x[1])[0] if error_types else "无数据"

        # 维度3：行为分析
        total_hw = len(submissions)
        on_time = sum(1 for s in submissions if s.get("status") != "submitted")
        punctuality = round(on_time / max(total_hw, 1) * 100, 1)

        reviewed = sum(1 for w in wrong_items if w.get("review_status") == "reviewed")
        collections = data_store.get_collections(student_id)

        # 维度4：学习节奏推断
        if total_hw >= 5:
            scored = [s for s in submissions if s.get("status") == "graded"]
            if scored:
                times = [s.get("submission_time", "") for s in scored]
                pace = self._infer_pace(scored, wrong_items)
            else:
                pace = "moderate"
        else:
            pace = "moderate"

        # 维度5：风险等级
        risk = self._assess_risk(submissions, wrong_items)

        # 综合平均分
        all_scores = []
        for sub in submissions:
            if sub.get("status") == "graded" and sub.get("max_score", 0) > 0:
                all_scores.append(sub["score"] / sub["max_score"] * 100)

        overall_avg = round(sum(all_scores) / len(all_scores), 1) if all_scores else 0.0

        # 综合趋势
        overall_trend = "stable"
        if len(subject_mastery) > 0:
            trends = [s.trend for s in subject_mastery]
            if trends.count("falling") > trends.count("rising"):
                overall_trend = "falling"
            elif trends.count("rising") > trends.count("falling"):
                overall_trend = "rising"

        profile = ComprehensiveProfile(
            student_id=student_id,
            student_name=user.username,
            class_name=user.class_name if hasattr(user, 'class_name') else "",
            overall_avg_score=overall_avg,
            overall_trend=overall_trend,
            subject_mastery=subject_mastery,
            error_types=dict(error_types),
            most_common_error=most_common,
            total_homeworks=total_hw,
            submission_punctuality=punctuality,
            wrong_book_items=len(wrong_items),
            reviewed_wrong_items=reviewed,
            collection_count=len(collections),
            learning_pace=pace,
            preferred_question_type=self._infer_preferred_type(submissions),
            risk_level=risk["level"],
            risk_reasons=risk["reasons"]
        )

        self.profiles[student_id] = profile
        return {"success": True, "data": profile.dict()}

    def _infer_pace(self, submissions: List[Dict], wrong_items: List[Dict]) -> str:
        """推断学习节奏"""
        avg_score = 0.0
        scored = [s for s in submissions if s.get("status") == "graded" and s.get("max_score", 0) > 0]
        if scored:
            rates = [s["score"] / s["max_score"] * 100 for s in scored]
            avg_score = sum(rates) / len(rates)

        if avg_score >= 85 and len(wrong_items) <= 3:
            return "fast"
        elif avg_score >= 60:
            return "moderate"
        else:
            return "slow"

    def _assess_risk(self, submissions: List[Dict], wrong_items: List[Dict]) -> Dict:
        """评估学业风险"""
        reasons = []
        risk_score = 0

        # 成绩分析
        graded = [s for s in submissions if s.get("status") == "graded" and s.get("max_score", 0) > 0]
        if graded:
            rates = [s["score"] / s["max_score"] * 100 for s in graded]
            avg = sum(rates) / len(rates)

            if avg < 50:
                risk_score += 3
                reasons.append("平均得分率过低（低于50%）")
            elif avg < 65:
                risk_score += 2
                reasons.append("平均得分率偏低（低于65%）")

            # 趋势检测
            if len(rates) >= 3:
                if rates[-1] < rates[-2] < rates[-3]:
                    risk_score += 2
                    reasons.append("连续三次成绩下滑")

        # 错题积压
        unreviewed = sum(1 for w in wrong_items if w.get("review_status") != "reviewed")
        if unreviewed >= 10:
            risk_score += 2
            reasons.append(f"错题积压严重（{unreviewed}题未复习）")
        elif unreviewed >= 5:
            risk_score += 1
            reasons.append(f"有{unreviewed}道错题待复习")

        # 作业提交
        if len(submissions) == 0:
            risk_score += 2
            reasons.append("尚未提交任何作业")

        if risk_score >= 4:
            level = "high"
        elif risk_score >= 2:
            level = "medium"
        else:
            level = "low"

        if not reasons:
            reasons.append("目前学习状态良好")

        return {"level": level, "reasons": reasons}

    def _infer_preferred_type(self, submissions: List[Dict]) -> str:
        """推断学生擅长的题型"""
        # 简化版：根据作业内容推断
        type_scores = {"single": [], "essay": [], "calculation": [], "multiple": []}

        for sub in submissions:
            answers = sub.get("answers", [])
            for ans in answers:
                # 答案长度可以粗略推断题型偏好
                text = str(ans.get("answer", ""))
                if len(text) < 5:
                    type_scores["single"].append(1)
                elif len(text) > 100:
                    type_scores["essay"].append(1)

        best_type = max(type_scores.items(), key=lambda x: len(x[1]), default=("single", []))
        return best_type[0] if best_type[1] else "unknown"

    def get_profile(self, student_id: str) -> Optional[Dict]:
        """获取学生画像（先查缓存）"""
        if student_id in self.profiles:
            return {"success": True, "data": self.profiles[student_id].dict()}
        return self.build_profile(student_id)

    def get_class_profiles(self, class_name: str) -> Dict:
        """
        获取班级所有学生的画像汇总

        Args:
            class_name: 班级名称

        Returns:
            班级画像汇总
        """
        students = [u for u in data_store.users.values()
                    if hasattr(u, 'class_name') and u.class_name == class_name and u.role == "student"]

        profiles = []
        avg_scores = []
        risk_counts = {"high": 0, "medium": 0, "low": 0}

        for student in students:
            result = self.build_profile(student.user_id)
            if result["success"]:
                p = result["data"]
                profiles.append(p)
                avg_scores.append(p["overall_avg_score"])
                risk_counts[p["risk_level"]] += 1

        return {
            "success": True,
            "data": {
                "class_name": class_name,
                "student_count": len(profiles),
                "class_avg_score": round(sum(avg_scores) / max(len(avg_scores), 1), 1),
                "risk_distribution": risk_counts,
                "profiles": profiles
            }
        }
