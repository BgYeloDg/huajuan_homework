"""
智能题目生成智能体模块

基于 RAG 知识库和学生错题历史，利用 LLM 自动生成个性化练习题。
支持按知识点、难度、题型生成题目，自动附带答案和解析。
"""

import os
import random
from typing import List, Dict, Optional
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from utils.llm_client import LLMClient
from utils.rag_utils import RAGRetriever


class GeneratedQuestion(BaseModel):
    """AI 生成的题目"""
    question_type: str = Field(description="题型：single, multiple, essay, calculation, fill")
    content: str = Field(description="题目内容")
    options: List[str] = Field(default_factory=list, description="选项列表（选择题专用）")
    correct_answer: str = Field(description="正确答案")
    explanation: str = Field(description="解题思路和详细解析")
    knowledge_point: str = Field(description="考查的知识点")
    difficulty: str = Field(description="难度：easy, medium, hard")
    score: int = Field(description="建议分值")


class GeneratedQuestionSet(BaseModel):
    """生成的题目集合"""
    subject: str = Field(description="学科")
    topic: str = Field(description="主题/知识点")
    total_questions: int = Field(description="题目总数")
    total_score: int = Field(description="总分值")
    questions: List[GeneratedQuestion] = Field(description="题目列表")


class QuestionGenerationAgent:
    """
    智能题目生成智能体 (P0 优先级)

    基于 RAG 知识库内容 + 学生错题历史 + LLM 能力，自动生成个性化练习题。
    核心能力：
    - 根据知识点自动出题
    - 根据难度自动调整
    - 根据学生错题历史避免重复错误类型
    - 每题附带详细解析和答案
    """

    def __init__(self, rag_retriever=None):
        self.llm_client = LLMClient()
        self.rag_retriever = rag_retriever or RAGRetriever()
        self.parser = PydanticOutputParser(pydantic_object=GeneratedQuestionSet)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('QUESTION_GEN_MODEL', _default)
        self.fast_model = os.environ.get('QUESTION_GEN_FAST_MODEL', _default)

        self.generation_prompt = PromptTemplate(
            template="""你是一个资深的出题专家，请根据以下信息生成练习题。

学科：{subject}
知识点：{knowledge_points}
难度：{difficulty}
题目数量：{count}
题型偏好：{question_types}
参考资料：{reference_content}

出题要求：
1. 题目要覆盖指定的知识点，从易到难递进
2. 选择题需提供4个选项，其中有且仅有一个正确答案
3. 每题必须附带详细的解题思路和知识点解析
4. 题目要具有区分度，能测试学生的真实掌握水平
5. 避免纯记忆性题目，注重理解和应用能力考查
6. 分值建议：简单题5分、中等题10分、难题15-20分

{format_instructions}""",
            input_variables=["subject", "knowledge_points", "difficulty", "count",
                           "question_types", "reference_content"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )

        self.personalized_prompt = PromptTemplate(
            template="""你是一个资深的出题专家，请根据学生的错题历史，生成针对性的变式练习题。

学科：{subject}
知识点：{knowledge_points}
学生错题历史：
{wrong_history}

请生成 {count} 道变式练习题，要求：
1. 考察相同的知识点，但题目数据和表述方式不同
2. 避免学生因为记住原题答案而直接作答
3. 难度适当提升10-20%，帮助学生真正掌握
4. 每题附带详细解析

{format_instructions}""",
            input_variables=["subject", "knowledge_points", "wrong_history", "count"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )

    def generate(self, subject: str, knowledge_points: str, difficulty: str = "medium",
                 count: int = 5, question_types: List[str] = None) -> Dict:
        """
        生成练习题

        Args:
            subject: 学科名称
            knowledge_points: 知识点描述
            difficulty: 难度 easy/medium/hard
            count: 生成题目数量
            question_types: 偏好的题型列表

        Returns:
            包含生成题目的字典
        """
        if question_types is None:
            question_types = ["single", "essay", "calculation", "fill"]

        # RAG 检索相关知识背景
        rag_results = self.rag_retriever.search_with_retry(
            f"{subject} {knowledge_points}", top_k=5
        )
        reference_content = "\n---\n".join([
            r['content'][:500] for r in rag_results
        ]) if rag_results else "无参考内容，请基于自身知识出题"

        prompt_text = self.generation_prompt.format(
            subject=subject,
            knowledge_points=knowledge_points,
            difficulty=difficulty,
            count=count,
            question_types="、".join(question_types),
            reference_content=reference_content
        )

        messages = [
            {"role": "system", "content": f"你是一个{subject}学科的资深出题专家，擅长设计有区分度、符合教学大纲的练习题。"},
            {"role": "user", "content": prompt_text}
        ]

        try:
            response = self.llm_client.chat(messages, model=self.model)
            result_text = response.choices[0].message.content
            parsed_result = self.parser.parse(result_text)

            return {
                "success": True,
                "data": parsed_result.dict(),
                "generated_at": "question_generation_agent",
                "model_used": self.model,
                "rag_references": len(rag_results)
            }
        except Exception as e:
            # 降级：生成基础题目
            return self._generate_fallback(subject, knowledge_points, difficulty, count, reference_content)

    def generate_personalized(self, subject: str, knowledge_points: str,
                              wrong_history: List[Dict], count: int = 3) -> Dict:
        """
        基于学生错题历史生成个性化变式题

        Args:
            subject: 学科
            knowledge_points: 知识点
            wrong_history: 学生错题历史列表
            count: 生成数量

        Returns:
            包含个性化题目的字典
        """
        wrong_text = ""
        for i, w in enumerate(wrong_history[:5]):
            wrong_text += f"错题{i+1}：{w.get('question_content', '')}\n"
            wrong_text += f"学生错误答案：{w.get('student_answer', '')}\n"
            wrong_text += f"正确答案：{w.get('correct_answer', '')}\n"
            wrong_text += f"错误类型：{w.get('error_type', '未知')}\n\n"

        prompt_text = self.personalized_prompt.format(
            subject=subject,
            knowledge_points=knowledge_points,
            wrong_history=wrong_text,
            count=count
        )

        messages = [
            {"role": "system", "content": f"你是一个{subject}学科的出题专家，擅长根据学生的薄弱点设计变式训练题。"},
            {"role": "user", "content": prompt_text}
        ]

        try:
            response = self.llm_client.chat(messages, model=self.model)
            result_text = response.choices[0].message.content
            parsed_result = self.parser.parse(result_text)

            return {
                "success": True,
                "data": parsed_result.dict(),
                "personalized": True,
                "generated_at": "question_generation_agent",
                "model_used": self.model
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "data": None
            }

    def generate_adaptive_test(self, current_difficulty: str = "medium",
                                last_result: bool = None) -> Dict:
        """
        自适应测试：根据学生上次答题结果自动调整下一题难度
        - 做对 → 难度提升一级
        - 做错 → 难度降低一级

        Args:
            current_difficulty: 当前难度
            last_result: 上一题是否正确

        Returns:
            建议的下一题难度
        """
        difficulty_order = ["easy", "medium", "hard"]
        current_idx = difficulty_order.index(current_difficulty) if current_difficulty in difficulty_order else 1

        if last_result is True and current_idx < len(difficulty_order) - 1:
            next_difficulty = difficulty_order[current_idx + 1]
            action = "upgrade"
        elif last_result is False and current_idx > 0:
            next_difficulty = difficulty_order[current_idx - 1]
            action = "downgrade"
        else:
            next_difficulty = current_difficulty
            action = "maintain"

        return {
            "current_difficulty": current_difficulty,
            "next_difficulty": next_difficulty,
            "action": action,
            "stable": current_difficulty == next_difficulty
        }

    def _generate_fallback(self, subject: str, knowledge_points: str,
                           difficulty: str, count: int, reference: str) -> Dict:
        """降级生成方案"""
        score_map = {"easy": 5, "medium": 10, "hard": 15}
        score = score_map.get(difficulty, 10)

        questions = []
        for i in range(count):
            questions.append(GeneratedQuestion(
                question_type="essay",
                content=f"请阐述{knowledge_points}的相关内容",
                correct_answer=f"参考答案请参考{difficulty}难度{knowledge_points}的标准答案",
                explanation=f"本题考查{knowledge_points}的基本概念",
                knowledge_point=knowledge_points,
                difficulty=difficulty,
                score=score
            ).dict())

        return {
            "success": True,
            "data": {
                "subject": subject,
                "topic": knowledge_points,
                "total_questions": count,
                "total_score": score * count,
                "questions": questions
            },
            "generated_at": "question_generation_agent_fallback",
            "model_used": "fallback"
        }

    def generate_by_template(self, template_type: str, subject: str,
                             knowledge_point: str, difficulty: str) -> Dict:
        """
        按模板生成题目（快速生成，不调 LLM）

        Args:
            template_type: 模板类型
            subject: 学科
            knowledge_point: 知识点
            difficulty: 难度

        Returns:
            生成的题目
        """
        templates = {
            "概念理解": {
                "single": "关于{知识点的理解，以下说法正确的是：",
                "essay": "请用你自己的语言解释{知识点，并举例说明其在实际中的应用。"
            },
            "计算应用": {
                "calculation": "已知条件：[X]，请计算{知识点相关的值",
                "fill": "公式 {知识点相关公式中缺失的部分应填入：____"
            },
            "分析推理": {
                "essay": "请分析{知识点与其他相关概念之间的联系和区别",
                "single": "以下哪个选项最能体现{知识点的核心原理？"
            }
        }

        template = templates.get(template_type, templates["概念理解"])
        q_type, q_content = random.choice(list(template.items()))

        content = q_content.replace("{知识点", knowledge_point)
        content = content.replace("{", "").replace("}", "")

        return {
            "type": q_type,
            "content": content,
            "knowledge_point": knowledge_point,
            "difficulty": difficulty,
            "template": template_type,
            "score": {"easy": 5, "medium": 10, "hard": 15}.get(difficulty, 10)
        }
