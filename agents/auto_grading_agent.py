"""
自动批改智能体模块

批量自动批改学生提交的作业，支持调用 AI 评分工作流逐份批改，
生成批改汇总报告，大幅减轻教师手动批改工作量。
"""

import os
from typing import List, Dict, Optional
from datetime import datetime
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.data_store import data_store


class BatchGradingItem(BaseModel):
    """单份批改结果"""
    submission_id: str = Field(description="提交ID")
    student_id: str = Field(description="学生ID")
    student_name: str = Field(description="学生姓名")
    score: int = Field(description="得分")
    max_score: int = Field(description="满分")
    accuracy: float = Field(description="得分率")
    feedback: str = Field(description="教师反馈")
    ai_analysis: str = Field(description="AI 分析")
    grading_time: str = Field(description="批改时间")


class BatchGradingReport(BaseModel):
    """批量批改报告"""
    homework_id: str = Field(description="作业ID")
    homework_title: str = Field(description="作业标题")
    total_submissions: int = Field(description="总提交数")
    graded_count: int = Field(description="已批改数")
    avg_score: float = Field(description="平均分")
    highest_score: int = Field(description="最高分")
    lowest_score: int = Field(description="最低分")
    pass_rate: float = Field(description="及格率")
    results: List[BatchGradingItem] = Field(description="各份批改结果")
    summary: str = Field(description="批改总结")


class AutoGradingAgent:
    """
    自动批改智能体 (P1 优先级)

    核心能力：
    - 批量获取待批改的提交
    - 调用 AI 评分流程逐份批改
    - 生成班级批改汇总报告
    - 支持教师审核和手动修正
    """

    def __init__(self):
        self.llm_client = LLMClient()
        self.parser = PydanticOutputParser(pydantic_object=BatchGradingReport)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('AUTO_GRADING_MODEL', _default)
        self.fast_model = os.environ.get('AUTO_GRADING_FAST_MODEL', _default)

        self.summary_prompt = PromptTemplate(
            template="""你是一个教学分析专家。请根据以下批改结果生成班级汇总报告。

作业标题：{homework_title}
批改结果：
{grading_results}

请生成：
1. 班级整体情况概述（50字以内）
2. 主要错误集中的知识点
3. 教学建议（针对教师）
4. 需要重点关注的学生

按照简洁明了的方式组织信息。""",
            input_variables=["homework_title", "grading_results"]
        )

    def batch_grade(self, homework_id: str) -> Dict:
        """
        批量自动批改指定作业的所有提交

        Args:
            homework_id: 作业ID

        Returns:
            批量批改报告
        """
        # 获取作业信息
        homework = data_store.get_homework_detail(homework_id)
        if not homework:
            return {"success": False, "error": "作业不存在", "data": None}

        # 获取所有提交
        submissions = data_store.get_submissions_by_homework(homework_id)
        if not submissions:
            return {"success": False, "error": "没有学生提交", "data": None}

        # 筛选未批改的提交
        ungraded = [s for s in submissions if s["status"] != "graded"]

        # 逐份批改（这里用规则评分作为演示，实际可集成 grading_workflow）
        results = []
        for sub in ungraded:
            grading_item = self._grade_single(sub, homework)
            results.append(grading_item)

        # 更新数据存储中的批改状态 + 自动生成错题本
        for item in results:
            data_store.grade_submission(
                item.submission_id,
                item.score,
                item.feedback,
                item.ai_analysis
            )
            # 自动将错误题目加入错题本
            self._sync_wrong_book(item, homework)

        # 计算统计数据
        all_items = results[:]
        # 也包含已经批改的
        for sub in submissions:
            if sub["status"] == "graded":
                user = data_store.users.get(sub["student_id"])
                all_items.append(BatchGradingItem(
                    submission_id=sub["submission_id"],
                    student_id=sub["student_id"],
                    student_name=user.username if user else "",
                    score=sub["score"],
                    max_score=sub["max_score"],
                    accuracy=round(sub["score"] / max(sub["max_score"], 1) * 100, 1),
                    feedback=sub["feedback"],
                    ai_analysis=sub.get("ai_analysis", ""),
                    grading_time=""
                ))

        if not all_items:
            return {"success": False, "error": "没有可批改的提交", "data": None}

        scores = [r.score for r in all_items]
        scores.sort()

        report = {
            "homework_id": homework_id,
            "homework_title": homework["title"],
            "total_submissions": len(all_items),
            "graded_count": len(all_items),
            "avg_score": round(sum(scores) / len(scores), 1),
            "highest_score": max(scores),
            "lowest_score": min(scores),
            "pass_rate": round(sum(1 for s in scores if s >= homework["max_score"] * 0.6) / len(scores) * 100, 1),
            "results": [r.dict() if hasattr(r, 'dict') else r for r in all_items],
            "summary": self._generate_summary(all_items, homework)
        }

        return {
            "success": True,
            "data": report,
            "graded_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "auto_graded": len(results)
        }

    def _grade_single(self, submission: Dict, homework: Dict) -> BatchGradingItem:
        """
        批改单份提交（规则评分 + AI 分析）

        对选择题/填空题使用规则匹配，对问答题使用 AI 分析
        对文件提交（OCR 解析内容），使用 AI 整体评分
        """
        answers = submission.get("answers", [])
        questions = homework.get("questions", [])
        max_score = homework.get("max_score", 100)

        # 检测是否为文件提交（OCR 解析模式）
        is_file_submission = (
            len(answers) == 1 and
            isinstance(answers[0], dict) and
            answers[0].get("type") == "file"
        )
        ocr_content = submission.get("content", "")

        total_score = 0
        feedback_parts = []
        analysis_parts = []

        # 文件提交模式：使用 AI 整份评分
        if is_file_submission and ocr_content:
            total_score = self._ai_grade_full_submission(ocr_content, questions, max_score)
            feedback_parts.append(f"文件提交已通过OCR解析，AI综合评分：{total_score}/{max_score}")
            analysis_parts.append(f"OCR解析内容预览：{ocr_content[:200]}...")
            return self._build_result(submission, total_score, max_score,
                                      "\n".join(feedback_parts), "\n".join(analysis_parts))

        for q in questions:
            q_id = q.get("question_id", "")
            q_type = q.get("type", "")
            q_score = q.get("score", 10)
            correct = q.get("correct_answer", "")
            student_ans = ""

            # 查找学生答案
            for ans in answers:
                if ans.get("question_id") == q_id:
                    student_ans = ans.get("answer", "")
                    break

            if not student_ans:
                feedback_parts.append(f"第{q_id}题：未作答（0/{q_score}分）")
                continue

            if q_type == "single":
                # 单选题：精确匹配
                if str(student_ans).strip().upper() == str(correct).strip().upper():
                    total_score += q_score
                    feedback_parts.append(f"第{q_id}题：正确（{q_score}/{q_score}分）")
                else:
                    feedback_parts.append(f"第{q_id}题：答案错误，正确答案是 {correct}（0/{q_score}分）")
            elif q_type == "multiple":
                # 多选题：集合匹配
                student_set = set(str(student_ans).replace('[', '').replace(']', '').replace('"', '').split(','))
                correct_set = set(str(correct).replace('[', '').replace(']', '').replace('"', '').split(','))
                if student_set == correct_set:
                    total_score += q_score
                    feedback_parts.append(f"第{q_id}题：正确（{q_score}/{q_score}分）")
                else:
                    feedback_parts.append(f"第{q_id}题：答案错误，正确答案是 {correct}（0/{q_score}分）")
            elif q_type == "fill":
                # 填空题：模糊匹配
                if str(student_ans).strip().lower() == str(correct).strip().lower():
                    total_score += q_score
                    feedback_parts.append(f"第{q_id}题：正确（{q_score}/{q_score}分）")
                else:
                    similarity = self._text_similarity(str(student_ans), str(correct))
                    partial = round(q_score * similarity)
                    total_score += partial
                    feedback_parts.append(f"第{q_id}题：部分正确（{partial}/{q_score}分）")
            elif q_type in ("essay", "calculation"):
                # 问答题/计算题：AI 辅助评分
                partial = self._ai_score_essay(student_ans, correct, q_content=q.get("content", ""))
                total_score += partial
                feedback_parts.append(f"第{q_id}题：AI评分（{partial}/{q_score}分）")

        total_score = min(total_score, max_score)

        # 生成 AI 分析
        analysis = self._generate_analysis(answers, questions, total_score, max_score)

        user = data_store.users.get(submission.get("student_id", ""))
        student_name = user.username if user else ""

        return BatchGradingItem(
            submission_id=submission.get("submission_id", ""),
            student_id=submission.get("student_id", ""),
            student_name=student_name,
            score=total_score,
            max_score=max_score,
            accuracy=round(total_score / max(max_score, 1) * 100, 1),
            feedback="\n".join(feedback_parts),
            ai_analysis=analysis,
            grading_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

    def _text_similarity(self, text1: str, text2: str) -> float:
        """简单的文本相似度计算"""
        if not text1 or not text2:
            return 0.0
        set1 = set(text1)
        set2 = set(text2)
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        return intersection / max(union, 1)

    def _ai_score_essay(self, student_answer: str, correct_answer: str,
                        q_content: str = "") -> int:
        """使用 AI 对问答题进行评分"""
        try:
            prompt_text = f"""你是一个客观的作业评分老师。请对以下问答题进行评分。

题目：{q_content}
参考答案要点：{correct_answer}
学生答案：{student_answer}

评分规则：
- 完全正确：满分
- 基本正确但缺少部分要点：80%分
- 部分正确：50%分
- 仅有相关概念但不正确：20%分
- 完全错误或未作答：0分

请只返回一个0到10之间的整数分数，不要其他内容。"""

            messages = [
                {"role": "system", "content": "你是一个严格的评分老师，只返回分数数字。"},
                {"role": "user", "content": prompt_text}
            ]

            response = self.llm_client.chat(messages, model=self.fast_model)
            result = response.choices[0].message.content.strip()

            # 提取数字
            import re
            numbers = re.findall(r'\d+', result)
            if numbers:
                return min(int(numbers[0]), 10)
        except:
            pass

        # 降级：简单相似度评分
        similarity = self._text_similarity(student_answer, correct_answer)
        return round(similarity * 10)

    def _generate_analysis(self, answers: List[Dict], questions: List[Dict],
                           total_score: int, max_score: int) -> str:
        """生成 AI 学习分析"""
        accuracy = round(total_score / max(max_score, 1) * 100, 1)

        if accuracy >= 90:
            return "表现优秀！基本概念掌握牢固，继续保持。"
        elif accuracy >= 75:
            return "整体表现良好，部分知识点还需加强巩固。建议重点复习失分题对应的知识点。"
        elif accuracy >= 60:
            return "基本达标，但还存在较多知识漏洞。建议系统复习相关章节，重点练习薄弱环节。"
        else:
            return "基础较弱，建议从基本概念入手，多做基础练习题，逐步提升。"

    def _generate_summary(self, results: List[BatchGradingItem],
                          homework: Dict) -> str:
        """生成班级批改总结"""
        scores = [r.score for r in results]
        avg = round(sum(scores) / len(scores), 1) if scores else 0
        high = max(scores) if scores else 0
        low = min(scores) if scores else 0

        weak_students = [r.student_name for r in results if r.accuracy < 60]

        summary = f"本次作业「{homework['title']}」班级平均分 {avg}，最高 {high}，最低 {low}。"
        if weak_students:
            summary += f"需重点关注的学生：{'、'.join(weak_students[:3])}。"

        return summary

    def _sync_wrong_book(self, grading_item: BatchGradingItem, homework: Dict):
        """将批改中的错题自动同步到学生错题本"""
        submission_id = grading_item.submission_id
        student_id = grading_item.student_id
        
        if not student_id:
            return
        
        # 获取提交详情
        submission_detail = data_store.get_submission_detail(submission_id)
        if not submission_detail:
            return
        
        answers = submission_detail.get("answers", [])
        questions = homework.get("questions", [])
        
        for q in questions:
            q_id = q.get("question_id", "")
            q_type = q.get("type", "")
            q_score = q.get("score", 10)
            correct = q.get("correct_answer", "")
            q_content = q.get("content", "")
            
            student_ans = ""
            for ans in answers:
                if ans.get("question_id") == q_id:
                    student_ans = ans.get("answer", "")
                    break
            
            # 判断是否答错
            is_wrong = False
            error_type = "其他"
            
            if not student_ans:
                is_wrong = True
                error_type = "未作答"
            elif q_type == "single":
                if str(student_ans).strip().upper() != str(correct).strip().upper():
                    is_wrong = True
                    error_type = "概念理解错误"
            elif q_type == "multiple":
                student_set = set(str(student_ans).replace('[', '').replace(']', '').replace('"', '').split(','))
                correct_set = set(str(correct).replace('[', '').replace(']', '').replace('"', '').split(','))
                if student_set != correct_set:
                    is_wrong = True
                    error_type = "概念理解错误"
            elif q_type == "fill":
                if str(student_ans).strip().lower() != str(correct).strip().lower():
                    similarity = self._text_similarity(str(student_ans), str(correct))
                    if similarity < 0.7:
                        is_wrong = True
                        error_type = "计算错误" if any(c.isdigit() for c in str(correct)) else "概念理解错误"
            elif q_type in ("essay", "calculation"):
                ai_score = self._ai_score_essay(student_ans, correct, q_content)
                if ai_score < q_score * 0.6:
                    is_wrong = True
                    error_type = "计算错误" if q_type == "calculation" else "概念理解错误"
            
            if is_wrong:
                error_analysis = f"正确答案：{correct}\n题目分值：{q_score}分"
                data_store.add_wrong_book_item(
                    student_id=student_id,
                    homework_id=homework.get("homework_id", ""),
                    question_id=q_id,
                    question_content=q_content,
                    student_answer=str(student_ans),
                    correct_answer=str(correct),
                    error_type=error_type,
                    error_analysis=error_analysis
                )

    def preview_batch(self, homework_id: str) -> Dict:
        """
        预览待批改的提交（不实际批改）

        Args:
            homework_id: 作业ID

        Returns:
            待批改的提交列表
        """
        homework = data_store.get_homework_detail(homework_id)
        if not homework:
            return {"success": False, "error": "作业不存在"}

        submissions = data_store.get_submissions_by_homework(homework_id)
        pending = [s for s in submissions if s["status"] != "graded"]

        return {
            "success": True,
            "homework_title": homework["title"],
            "total_submissions": len(submissions),
            "pending_count": len(pending),
            "pending_list": [
                {
                    "submission_id": s["submission_id"],
                    "student_name": s.get("student_name", ""),
                    "submission_time": s.get("submission_time", ""),
                    "answer_count": len(s.get("answers", []))
                }
                for s in pending
            ]
        }

    def _ai_grade_full_submission(self, ocr_content: str, questions: List[Dict],
                                   max_score: int) -> int:
        """对 OCR 解析的文件提交进行 AI 整份评分"""
        if not ocr_content or not questions:
            return 0

        try:
            # 构建题目描述
            q_descriptions = []
            for q in questions:
                q_id = q.get("question_id", "")
                q_content = q.get("content", "")
                q_score = q.get("score", 10)
                q_correct = q.get("correct_answer", "")
                q_descriptions.append(
                    f"题号{q_id}（{q_score}分）：{q_content}\n  参考答案：{q_correct}"
                )
            questions_text = "\n".join(q_descriptions)

            prompt = f"""你是一个作业批改老师。学生以文件方式提交了作业，OCR 识别内容如下：

【学生作业内容（OCR识别）】
{ocr_content[:3000]}

【题目及参考答案】
{questions_text}

【满分】{max_score}分

请根据学生回答情况综合评分，返回 JSON 格式：
{{"score": <整数分数>, "reason": "<一句话理由>"}}
只返回 JSON，不要其他内容。"""

            response = self.llm_client.chat([{"role": "user", "content": prompt}])
            result = response.choices[0].message.content if hasattr(response, 'choices') else str(response)
            import json, re
            # 尝试提取 JSON
            json_match = re.search(r'\{[^}]+\}', result)
            if json_match:
                data = json.loads(json_match.group())
                score = int(data.get("score", 0))
                return min(score, max_score)

            # 降级：按内容长度比例给基础分
            numbers = re.findall(r'\d+', result)
            if numbers:
                return min(int(numbers[0]), max_score)

        except Exception as e:
            print(f"[AutoGrading] AI 整份评分失败: {e}")

        # 最终降级：给基础分
        return max(1, max_score // 2)

    def _build_result(self, submission: Dict, total_score: int, max_score: int,
                      feedback: str, analysis: str) -> 'BatchGradingItem':
        """构建批改结果对象"""
        user = data_store.users.get(submission.get("student_id", ""))
        student_name = user.username if user else ""
        return BatchGradingItem(
            submission_id=submission.get("submission_id", ""),
            student_id=submission.get("student_id", ""),
            student_name=student_name,
            score=total_score,
            max_score=max_score,
            accuracy=round(total_score / max(max_score, 1) * 100, 1),
            feedback=feedback,
            ai_analysis=analysis,
            grading_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
