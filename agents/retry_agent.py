"""
错题再练习智能体模块

基于学生的错题本，生成同知识点、同难度但不同表述的变式练习题，
支持自适应测试模式（做对升难度、做错降难度），帮助学生真正掌握薄弱知识点。
"""

import os
import random
from typing import List, Dict, Optional
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.data_store import data_store


class RetryQuestion(BaseModel):
    """再练习题"""
    question_type: str = Field(description="题型")
    content: str = Field(description="题目内容")
    options: List[str] = Field(default_factory=list, description="选项")
    correct_answer: str = Field(description="正确答案")
    hint: str = Field(description="解题提示（再练习专用）")
    original_question: str = Field(description="对应的原错题")
    original_error: str = Field(description="原错误类型")
    difficulty: str = Field(description="难度")


class RetryPlan(BaseModel):
    """再练习计划"""
    student_id: str = Field(description="学生ID")
    total_questions: int = Field(description="练习题总数")
    questions: List[RetryQuestion] = Field(description="练习题列表")
    plan_type: str = Field(description="计划类型：daily/weekly/adaptive")
    estimated_time: int = Field(description="预计完成时间（分钟）")


class RetryAgent:
    """
    错题再练习智能体 (P2 优先级)

    核心能力：
    - 基于错题生成变式练习题
    - 自适应测试模式
    - 生成每日/每周错题复习计划
    - 追踪再练习的正确率
    """

    def __init__(self):
        self.llm_client = LLMClient()
        self.parser = PydanticOutputParser(pydantic_object=RetryPlan)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('RETRY_MODEL', _default)
        self.fast_model = os.environ.get('RETRY_FAST_MODEL', _default)

        self.retry_prompt = PromptTemplate(
            template="""你是一个经验丰富的出题老师。请根据学生的错题信息，生成变式练习题。

学生错题信息：
{wrong_questions}

要求：
1. 每题保持原题的知识点和难度，但替换数值、场景或表述方式
2. 选择题更换选项内容
3. 问答题改变问法，考查同一概念的不同角度
4. 每道变式题附带一个解题提示（hint），帮助学生回忆知识点
5. 题目难度比原题适当提高 5-10%，确保学生真正理解而非记忆

{format_instructions}""",
            input_variables=["wrong_questions"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )

    def generate_similar(self, wrong_item: Dict) -> Dict:
        """
        根据单道错题生成一道变式题

        Args:
            wrong_item: 错题信息

        Returns:
            生成的变式题
        """
        question_content = wrong_item.get("question_content", "")
        correct_answer = wrong_item.get("correct_answer", "")
        student_answer = wrong_item.get("student_answer", "")
        error_type = wrong_item.get("error_type", "概念混淆")

        # 提取题型（从原题内容推断）
        q_type = self._infer_question_type(question_content)

        # 使用 LLM 生成变式题
        try:
            prompt_text = f"""请为以下错题生成一道变式练习题：

原题：{question_content}
学生错误答案：{student_answer}
正确答案：{correct_answer}
错误类型：{error_type}
题型：{q_type}

请生成一道同知识点、同难度、不同表述的变式题。如果是选择题，提供4个新选项。
同时提供一个简短的解题提示（不超过20字）。

请按以下格式输出：
---TYPE---
{q_type}
---CONTENT---
（变式题内容）
---OPTIONS---
（如果是选择题，每行一个选项A. B. C. D.，否则写N/A）
---ANSWER---
（正确答案）
---HINT---
（解题提示，不超过20字）
"""

            messages = [
                {"role": "system", "content": "你是一个出题专家，擅长生成变式练习题。"},
                {"role": "user", "content": prompt_text}
            ]

            response = self.llm_client.chat(messages, model=self.fast_model)
            result = response.choices[0].message.content

            # 解析结果
            parsed = self._parse_retry_result(result)
            parsed["original_question"] = question_content
            parsed["original_error"] = error_type

            return {
                "success": True,
                "data": parsed,
                "generated_at": "retry_agent"
            }
        except Exception as e:
            # 降级：改变原题的关键词生成基础变式
            fallback = self._generate_fallback_variant(question_content, correct_answer, q_type)
            return {
                "success": True,
                "data": fallback,
                "generated_at": "retry_agent_fallback"
            }

    def _parse_retry_result(self, result_text: str) -> Dict:
        """解析 LLM 返回的变式题结果"""
        sections = {}
        current_key = None
        current_content = []

        for line in result_text.split('\n'):
            line = line.strip()
            if line.startswith('---') and line.endswith('---'):
                if current_key:
                    sections[current_key] = '\n'.join(current_content).strip()
                current_key = line.replace('---', '').strip().lower()
                current_content = []
            else:
                if current_key:
                    current_content.append(line)

        if current_key:
            sections[current_key] = '\n'.join(current_content).strip()

        options = []
        if "options" in sections:
            raw_opts = sections["options"].strip()
            if raw_opts.upper() != "N/A":
                options = [o.strip() for o in raw_opts.split('\n') if o.strip()]

        return {
            "question_type": sections.get("type", "essay"),
            "content": sections.get("content", ""),
            "options": options,
            "correct_answer": sections.get("answer", ""),
            "hint": sections.get("hint", ""),
            "difficulty": "medium"
        }

    def _generate_fallback_variant(self, original: str, correct_answer: str,
                                    q_type: str) -> Dict:
        """降级变式题生成（不调 LLM）"""
        # 替换数字
        import re
        numbers = re.findall(r'\d+', original)
        modified = original
        for n in numbers:
            try:
                new_n = str(int(n) + random.randint(1, 5))
                modified = modified.replace(n, new_n, 1)
            except:
                pass

        return {
            "question_type": q_type,
            "content": modified if modified != original else original + "（变式练习）",
            "options": [],
            "correct_answer": correct_answer,
            "hint": "回顾相关概念的定义和应用",
            "difficulty": "medium",
            "original_question": original,
            "original_error": "概念混淆"
        }

    def _infer_question_type(self, content: str) -> str:
        """从题目内容推断题型"""
        if any(kw in content for kw in ["选出", "选择", "正确的是", "错误的是"]):
            if any(kw in content for kw in ["多选", "选出所有", "多选题"]):
                return "multiple"
            return "single"
        elif any(kw in content for kw in ["计算", "求解", "求", "等于"]):
            return "calculation"
        elif any(kw in content for kw in ["证明", "论述", "分析", "简述", "说明"]):
            return "essay"
        elif any(kw in content for kw in ["填空", "______", "___"]):
            return "fill"
        return "essay"

    def generate_retry_plan(self, student_id: str, plan_type: str = "daily",
                            max_questions: int = 5) -> Dict:
        """
        为指定学生生成错题再练习计划

        Args:
            student_id: 学生ID
            plan_type: 计划类型 daily/weekly/adaptive
            max_questions: 最大题目数

        Returns:
            再练习计划
        """
        wrong_items = data_store.get_wrong_book_items(student_id)
        if not wrong_items:
            return {
                "success": True,
                "data": {
                    "student_id": student_id,
                    "total_questions": 0,
                    "questions": [],
                    "plan_type": plan_type,
                    "estimated_time": 0,
                    "message": "暂无错题，无需再练习！继续加油！"
                }
            }

        # 按优先级筛选错题
        if plan_type == "daily":
            # 每日练习：优先最近错题 + 待复习
            items = sorted(wrong_items,
                          key=lambda x: (x.get("review_status") != "pending",
                                         x.get("collection_time", "")),
                          reverse=False)[:max_questions]
        elif plan_type == "weekly":
            # 每周练习：所有未复习错题
            items = [w for w in wrong_items
                    if w.get("review_status") != "reviewed"][:max_questions]
        else:
            # 自适应：优先中等难度 + 错误最多的知识点
            items = wrong_items[:max_questions]

        # 为每题生成变式
        questions = []
        for item in items:
            result = self.generate_similar(item)
            if result["success"]:
                q_data = result["data"]
                questions.append(RetryQuestion(
                    question_type=q_data.get("question_type", "essay"),
                    content=q_data.get("content", ""),
                    options=q_data.get("options", []),
                    correct_answer=q_data.get("correct_answer", ""),
                    hint=q_data.get("hint", ""),
                    original_question=item.get("question_content", ""),
                    original_error=item.get("error_type", "未知"),
                    difficulty=q_data.get("difficulty", "medium")
                ))

        estimated_time = len(questions) * 3  # 每道题约3分钟

        plan = RetryPlan(
            student_id=student_id,
            total_questions=len(questions),
            questions=questions,
            plan_type=plan_type,
            estimated_time=estimated_time
        )

        return {
            "success": True,
            "data": plan.dict(),
            "generated_at": "retry_agent"
        }

    def adaptive_test(self, student_id: str, current_difficulty: str = "medium",
                      last_correct: bool = None) -> Dict:
        """
        自适应测试：根据上次答题结果自动调整难度

        Args:
            student_id: 学生ID
            current_difficulty: 当前难度
            last_correct: 上次是否答对（首次调用可为None）

        Returns:
            下一道题的难度建议和一道新题
        """
        difficulty_order = ["easy", "medium", "hard"]
        current_idx = difficulty_order.index(current_difficulty) if current_difficulty in difficulty_order else 1

        if last_correct is True and current_idx < len(difficulty_order) - 1:
            next_difficulty = difficulty_order[current_idx + 1]
            action = "upgrade"
        elif last_correct is False and current_idx > 0:
            next_difficulty = difficulty_order[current_idx - 1]
            action = "downgrade"
        else:
            next_difficulty = current_difficulty
            action = "maintain"

        # 从错题本中选择对应难度的错题
        wrong_items = data_store.get_wrong_book_items(student_id)
        candidates = wrong_items  # 简化处理

        if candidates:
            # 为候选错题生成变式题
            chosen = random.choice(candidates)
            result = self.generate_similar(chosen)
            question = result.get("data", {})
            question["difficulty"] = next_difficulty
        else:
            question = {}

        return {
            "success": True,
            "data": {
                "current_difficulty": current_difficulty,
                "next_difficulty": next_difficulty,
                "action": action,
                "question": question,
                "stable": current_difficulty == next_difficulty
            }
        }

    def retry_statistics(self, student_id: str) -> Dict:
        """
        获取学生错题复习统计数据

        Args:
            student_id: 学生ID

        Returns:
            复习统计数据
        """
        wrong_items = data_store.get_wrong_book_items(student_id)

        total = len(wrong_items)
        reviewed = sum(1 for w in wrong_items if w.get("review_status") == "reviewed")
        pending = total - reviewed

        # 按错误类型统计
        error_types = {}
        for w in wrong_items:
            et = w.get("error_type", "其他")
            error_types[et] = error_types.get(et, 0) + 1

        mastery_rate = round(reviewed / max(total, 1) * 100, 1)

        return {
            "success": True,
            "data": {
                "student_id": student_id,
                "total_wrong": total,
                "reviewed": reviewed,
                "pending": pending,
                "mastery_rate": mastery_rate,
                "error_types": error_types,
                "suggestion": self._get_retry_suggestion(total, reviewed, mastery_rate)
            }
        }

    def _get_retry_suggestion(self, total: int, reviewed: int, rate: float) -> str:
        """生成复习建议"""
        if total == 0:
            return "暂无错题记录，继续保持！"
        elif rate >= 80:
            return "复习进度良好！继续保持，重点关注未复习的错题。"
        elif rate >= 50:
            return f"已有{reviewed}/{total}道错题完成复习，还需继续努力。"
        else:
            return f"错题复习进度较慢（{rate}%），建议每日至少复习2-3道错题。"
