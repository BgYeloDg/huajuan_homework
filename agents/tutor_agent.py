"""
智能辅导智能体模块

上下文感知的智能辅导助教，读取学生完整学习档案（错题本、收藏、成绩趋势），
构建学习画像，生成个性化对话策略，实现因材施教的 AI 答疑功能。
"""

import os
from typing import List, Dict, Optional
from datetime import datetime
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.rag_utils import RAGRetriever
from utils.data_store import data_store


class StudentProfile(BaseModel):
    """学生学习画像"""
    student_id: str = Field(description="学生ID")
    student_name: str = Field(description="学生姓名")
    strong_subjects: List[str] = Field(description="优势学科")
    weak_subjects: List[str] = Field(description="薄弱学科")
    learning_style: str = Field(description="学习风格：视觉型/听觉型/动手型/混合型")
    avg_score: float = Field(description="平均得分率")
    score_trend: str = Field(description="成绩趋势：上升/稳定/下降")
    common_errors: List[str] = Field(description="常见错误类型")
    total_homeworks: int = Field(description="完成作业总数")
    mastered_topics: List[str] = Field(description="已掌握知识点")
    struggling_topics: List[str] = Field(description="薄弱知识点")


class TutorResponse(BaseModel):
    """辅导回答"""
    answer: str = Field(description="核心回答")
    explanation_level: str = Field(description="解释深度：基础/中等/进阶")
    related_concepts: List[str] = Field(description="关联知识点")
    follow_up_questions: List[str] = Field(description="建议追问")
    learning_tip: str = Field(description="学习建议")


class TutorAgent:
    """
    智能辅导智能体 (P1 优先级)

    上下文感知的 AI 辅导助教，核心能力：
    - 读取学生完整学习档案，构建学习画像
    - 根据学生水平调整回答深度
    - 结合 RAG 知识库给出准确解释
    - 关联学生错题，给出具体例子
    - 因材施教，不搞一刀切回答
    """

    def __init__(self, rag_retriever=None):
        self.llm_client = LLMClient()
        self.rag_retriever = rag_retriever or RAGRetriever()
        self.parser = PydanticOutputParser(pydantic_object=TutorResponse)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('TUTOR_MODEL', _default)
        self.fast_model = os.environ.get('TUTOR_FAST_MODEL', _default)
        self.student_profiles: Dict[str, StudentProfile] = {}

        self.tutor_prompt = PromptTemplate(
            template="""你是一个专业的 AI 辅导老师。请根据学生画像和问题，给出针对性回答。

【学生画像】
- 学生姓名：{student_name}
- 学习水平：{level}（平均得分率 {avg_score}%）
- 优势学科：{strong_subjects}
- 薄弱学科：{weak_subjects}
- 常见错误：{common_errors}
- 学习风格：{learning_style}
- 建议解释深度：{explanation_level}

【相关知识点资料】
{reference_content}

【学生最近错题】
{recent_wrong}

【学生当前问题】
{question}

【作业上下文】
{homework_context}

回答要求：
1. 用{explanation_level}难度水平解释，使用学生能理解的语言
2. 如果学生有相关错题，引用具体例子说明
3. 结合学生薄弱点给出针对性建议
4. 提出1-2个相关的追问帮助学生深入思考
5. 语气鼓励、耐心，像一位真正关心学生的老师

{format_instructions}""",
            input_variables=["student_name", "level", "avg_score", "strong_subjects",
                           "weak_subjects", "common_errors", "learning_style",
                           "explanation_level", "reference_content", "recent_wrong",
                           "question", "homework_context"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )

    def build_profile(self, student_id: str) -> StudentProfile:
        """
        构建学生学习画像

        综合分析：作业成绩、错题本、收藏知识点、提交历史

        Args:
            student_id: 学生ID

        Returns:
            学生画像对象
        """
        user = data_store.users.get(student_id)
        student_name = user.username if user else student_id

        # 收集学生所有提交
        submissions = data_store.get_student_submissions(student_id)
        total_homeworks = len(submissions)

        # 按学科统计成绩
        subject_scores = {}
        for sub in submissions:
            subject = sub.get("subject", "未知")
            score = sub.get("score", 0)
            max_score = sub.get("max_score", 100)
            if subject not in subject_scores:
                subject_scores[subject] = {"total": 0, "count": 0, "scores": []}
            subject_scores[subject]["total"] += score
            subject_scores[subject]["count"] += 1
            subject_scores[subject]["scores"].append(score / max(max_score, 1) * 100)

        # 判断强弱学科
        strong_subjects = []
        weak_subjects = []
        for subj, data in subject_scores.items():
            avg = data["total"] / max(data["count"], 1) * 100 / 100
            rate = (data["total"] / max(data["count"], 1)) / 100
            if rate >= 0.75:
                strong_subjects.append(subj)
            elif rate < 0.50:
                weak_subjects.append(subj)

        # 获取错题统计
        wrong_items = data_store.get_wrong_book_items(student_id)
        error_types = {}
        for item in wrong_items:
            et = item.get("error_type", "其他")
            error_types[et] = error_types.get(et, 0) + 1

        common_errors = sorted(error_types.items(), key=lambda x: x[1], reverse=True)
        common_errors = [e[0] for e in common_errors[:3]]

        # 成绩趋势
        score_trend = "稳定"
        scored_subs = [s for s in submissions if s.get("status") == "graded"]
        if len(scored_subs) >= 3:
            recent_scores = [s["score"] / max(s["max_score"], 1) * 100 for s in scored_subs[:3]]
            if len(recent_scores) >= 2:
                if recent_scores[0] > recent_scores[-1] + 5:
                    score_trend = "上升"
                elif recent_scores[0] < recent_scores[-1] - 5:
                    score_trend = "下降"

        # 计算平均分
        all_scores = []
        for s in submissions:
            if s.get("status") == "graded" and s.get("max_score", 0) > 0:
                all_scores.append(s["score"] / s["max_score"] * 100)
        avg_score = round(sum(all_scores) / len(all_scores), 1) if all_scores else 0.0

        # 获取收藏知识点
        collections = data_store.get_collections(student_id)
        mastered_topics = [c["knowledge_point"] for c in collections if c["master_status"] == "mastered"]
        struggling_topics = [c["knowledge_point"] for c in collections if c["master_status"] == "reviewing"]

        # 推断学习风格
        learning_style = self._infer_learning_style(wrong_items)

        profile = StudentProfile(
            student_id=student_id,
            student_name=student_name,
            strong_subjects=strong_subjects or ["无数据"],
            weak_subjects=weak_subjects or ["无数据"],
            learning_style=learning_style,
            avg_score=avg_score,
            score_trend=score_trend,
            common_errors=common_errors or ["无数据"],
            total_homeworks=total_homeworks,
            mastered_topics=mastered_topics,
            struggling_topics=struggling_topics
        )

        self.student_profiles[student_id] = profile
        return profile

    def _infer_learning_style(self, wrong_items: List[Dict]) -> str:
        """根据错题类型推断学生学习风格"""
        error_type_counts = {}
        for item in wrong_items:
            et = item.get("error_type", "")
            error_type_counts[et] = error_type_counts.get(et, 0) + 1

        calculation = sum(v for k, v in error_type_counts.items() if "计算" in k or "公式" in k)
        concept = sum(v for k, v in error_type_counts.items() if "概念" in k or "理解" in k)
        logic = sum(v for k, v in error_type_counts.items() if "逻辑" in k or "思路" in k)

        if calculation > concept and calculation > logic:
            return "动手型（需要多练习计算类题目）"
        elif concept > calculation and concept > logic:
            return "视觉型（需要多看概念图示和讲解视频）"
        elif logic > calculation and logic > concept:
            return "听觉型（需要多听讲解、梳理逻辑链）"
        return "混合型"

    def get_answer(self, student_id: str, question: str,
                   homework_context: str = "") -> Dict:
        """
        获取针对学生问题的个性化辅导回答

        Args:
            student_id: 学生ID
            question: 学生提问
            homework_context: 作业上下文（可选）

        Returns:
            包含个性化回答的字典
        """
        # 获取或构建学生画像
        profile = self.student_profiles.get(student_id)
        if not profile:
            profile = self.build_profile(student_id)

        # 决定解释深度
        if profile.avg_score >= 85:
            explanation_level = "进阶（可用专业术语，深入原理）"
            level = "优秀"
        elif profile.avg_score >= 60:
            explanation_level = "中等（用通俗语言，配合例子）"
            level = "中等"
        else:
            explanation_level = "基础（用最简单的话，多举生活例子）"
            level = "基础薄弱"

        # RAG检索相关知识
        rag_results = self.rag_retriever.search_with_retry(question, top_k=3)
        reference_content = "\n---\n".join([
            r['content'][:400] for r in rag_results
        ]) if rag_results else ""

        # 获取最近错题
        wrong_items = data_store.get_wrong_book_items(student_id)
        recent_wrong_text = ""
        for item in wrong_items[:3]:
            recent_wrong_text += f"- 错题：{item.get('question_content', '')[:50]}...（错误类型：{item.get('error_type', '未知')}）\n"

        if not recent_wrong_text:
            recent_wrong_text = "无最近错题记录"

        # 调用 LLM 生成回答
        try:
            prompt_text = self.tutor_prompt.format(
                student_name=profile.student_name,
                level=level,
                avg_score=profile.avg_score,
                strong_subjects="、".join(profile.strong_subjects),
                weak_subjects="、".join(profile.weak_subjects),
                common_errors="、".join(profile.common_errors),
                learning_style=profile.learning_style,
                explanation_level=explanation_level,
                reference_content=reference_content,
                recent_wrong=recent_wrong_text,
                question=question,
                homework_context=homework_context or "无特定作业上下文"
            )

            messages = [
                {"role": "system", "content": f"你是{profile.student_name}的专属 AI 辅导老师，正在帮助ta解决学习问题。"},
                {"role": "user", "content": prompt_text}
            ]

            response = self.llm_client.chat(messages, model=self.model)
            result_text = response.choices[0].message.content

            parsed = self.parser.parse(result_text)

            return {
                "success": True,
                "data": parsed.dict(),
                "student_profile": {
                    "name": profile.student_name,
                    "level": level,
                    "avg_score": profile.avg_score,
                    "explanation_depth": explanation_level
                },
                "answered_at": "tutor_agent",
                "model_used": self.model
            }
        except Exception as e:
            return {
                "success": True,
                "data": {
                    "answer": f"同学你好，关于这个问题，建议你先复习相关知识点的基本概念。",
                    "explanation_level": explanation_level,
                    "related_concepts": profile.struggling_topics[:3] if profile.struggling_topics else [],
                    "follow_up_questions": ["你能先用你自己的话复述一下这个概念吗？"],
                    "learning_tip": f"你的薄弱知识点主要在{'、'.join(profile.weak_subjects) if profile.weak_subjects else '多个学科'}，建议从基础概念开始，多做基础练习。"
                },
                "student_profile": {
                    "name": profile.student_name,
                    "level": level,
                    "avg_score": profile.avg_score
                },
                "answered_at": "tutor_agent_fallback"
            }

    def get_profile(self, student_id: str) -> Optional[Dict]:
        """获取学生画像"""
        profile = self.student_profiles.get(student_id)
        if profile:
            return profile.dict()
        return None

    def get_learning_advice(self, student_id: str) -> Dict:
        """获取学习建议（基于画像）"""
        profile = self.student_profiles.get(student_id)
        if not profile:
            profile = self.build_profile(student_id)

        advice = []
        if profile.weak_subjects and profile.weak_subjects != ["无数据"]:
            advice.append(f"重点提升学科：{'、'.join(profile.weak_subjects)}")
        if profile.score_trend == "下降":
            advice.append("⚠️ 最近成绩呈下降趋势，建议增加学习时间和练习量")
        if profile.common_errors and profile.common_errors != ["无数据"]:
            advice.append(f"重点改正的错误类型：{'、'.join(profile.common_errors)}")

        return {
            "success": True,
            "data": {
                "student_name": profile.student_name,
                "advice": advice if advice else ["继续保持当前学习状态，你的表现很稳定！"],
                "strong_subjects": profile.strong_subjects,
                "weak_subjects": profile.weak_subjects,
                "score_trend": profile.score_trend,
                "avg_score": profile.avg_score
            }
        }
