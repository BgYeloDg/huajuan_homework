import os
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List
from utils.llm_client import LLMClient

class GradingDetail(BaseModel):
    question_id: int = Field(description="题目序号")
    question_type: str = Field(description="题目类型")
    question_content: str = Field(description="题目内容")
    student_answer: str = Field(description="学生答案")
    correct_answer: str = Field(description="参考答案")
    score: int = Field(description="题目分值")
    earned_score: int = Field(description="学生得分")
    grading_criteria: str = Field(description="评分标准")
    comments: str = Field(description="批改评语")
    errors: List[str] = Field(description="错误点")
    suggestions: List[str] = Field(description="改进建议")

class GradingResult(BaseModel):
    total_score: int = Field(description="作业总分")
    earned_score: int = Field(description="学生得分")
    grading_details: List[GradingDetail] = Field(description="每道题的批改详情")
    overall_comments: str = Field(description="总体评语")
    strengths: List[str] = Field(description="优点")
    areas_to_improve: List[str] = Field(description="待改进之处")

class GradingAgent:
    def __init__(self):
        self.llm_client = LLMClient()
        self.parser = PydanticOutputParser(pydantic_object=GradingResult)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('GRADING_MODEL', _default)
        self.knowledge_model = os.environ.get('GRADING_KNOWLEDGE_MODEL', _default)
        self.prompt = PromptTemplate(
            template="你是一名专业的作业批改老师。请根据题目信息、知识点和学生答案进行公正、准确的批改。\n\n评分规则：\n1. 如果题目中有指定分数，按照指定分数评分\n2. 如果没有指定分数，按照题目难度分配分数：简单题70%基础分，中等题100%基础分，难题150%基础分\n3. 总分不得超过100分\n4. 只判断客观性错误（答案对错、计算错误、事实错误），不评价学生的主观理解和个人想法\n5. 如果学生答案是一个正确的陈述性知识（如定义、概念、事实），应给予满分\n6. 如果学生答案是一个错误的陈述性知识，应指出错误并给予0分\n\n题目信息：\n{questions}\n\n相关知识点：\n{knowledge}\n\n学生答案：\n{student_answer}\n\n请按照评分标准进行批改，给出详细的评语和改进建议。评语要简洁直接，只指出客观错误。\n\n{format_instructions}",
            input_variables=["questions", "knowledge", "student_answer"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
        self.knowledge_prompt = PromptTemplate(
            template="你是一名知识检索专家。请根据学科和题目主题，提供相关的知识点、评分标准和教学要点。\n\n学科：{subject}\n\n题目主题：{topics}\n\n请列出相关的知识点、概念定义、评分标准和常见错误。",
            input_variables=["subject", "topics"]
        )
    
    def grade(self, questions: list, knowledge: dict, student_answer: str) -> dict:
        try:
            if isinstance(knowledge, dict):
                knowledge_text = str(knowledge)
            else:
                knowledge_text = str(knowledge)
            
            expected_total_score = sum(q.get('score', 10) for q in questions) if isinstance(questions, list) else 100
            
            prompt_text = self.prompt.format(
                questions=str(questions),
                knowledge=knowledge_text,
                student_answer=student_answer
            )
            
            messages = [
                {"role": "system", "content": "你是一名专业的作业批改老师，擅长根据评分标准进行公正准确的批改。"},
                {"role": "user", "content": prompt_text}
            ]
            
            response = self.llm_client.chat(messages, model=self.model)
            result_text = response.choices[0].message.content
            
            try:
                parsed_result = self.parser.parse(result_text)
                
                if parsed_result.total_score != expected_total_score:
                    parsed_result.total_score = expected_total_score
                
                earned_score = sum(d.earned_score for d in parsed_result.grading_details)
                parsed_result.earned_score = earned_score
            except Exception as e:
                total_score = expected_total_score
                grading_details = []
                
                for i, q in enumerate(questions):
                    if isinstance(q, dict):
                        grading_details.append(GradingDetail(
                            question_id=q.get('id', i+1),
                            question_type=q.get('type', '计算题'),
                            question_content=q.get('content', ''),
                            student_answer=student_answer,
                            correct_answer="",
                            score=q.get('score', 10),
                            earned_score=0,
                            grading_criteria="自动评分",
                            comments="无法解析批改结果",
                            errors=[],
                            suggestions=["请重新提交"]
                        ))
                
                parsed_result = GradingResult(
                    total_score=total_score,
                    earned_score=0,
                    grading_details=grading_details,
                    overall_comments="批改解析失败",
                    strengths=[],
                    areas_to_improve=["需要重新提交"]
                )
            
            return {
                "success": True,
                "data": parsed_result.dict(),
                "graded_at": "grading_agent",
                "model_used": self.model
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "data": {
                    "total_score": 100,
                    "earned_score": 0,
                    "grading_details": [],
                    "overall_comments": "批改过程中发生错误",
                    "strengths": [],
                    "areas_to_improve": ["请重新提交作业"]
                },
                "graded_at": "grading_agent",
                "model_used": self.model
            }
    
    def grade_with_knowledge(self, questions: list, subject: str, student_answer: str) -> dict:
        topics = []
        for q in questions:
            if isinstance(q, dict):
                topics.append(q.get('content', '')[:30] if q.get('content') else '')
            else:
                topics.append(str(q)[:30])
        
        knowledge_prompt_text = self.knowledge_prompt.format(
            subject=subject,
            topics=', '.join(topics)
        )
        
        knowledge_messages = [
            {"role": "system", "content": "你是一名知识检索专家，擅长根据学科和题目主题提供相关知识点和评分标准。"},
            {"role": "user", "content": knowledge_prompt_text}
        ]
        
        knowledge_response = self.llm_client.chat(knowledge_messages, model=self.knowledge_model)
        knowledge = knowledge_response.choices[0].message.content
        
        prompt_text = self.prompt.format(
            questions=str(questions),
            knowledge=knowledge,
            student_answer=student_answer
        )
        
        messages = [
            {"role": "system", "content": "你是一名专业的作业批改老师，擅长根据评分标准进行公正准确的批改。"},
            {"role": "user", "content": prompt_text}
        ]
        
        response = self.llm_client.chat(messages, model=self.model)
        result_text = response.choices[0].message.content
        
        parsed_result = self.parser.parse(result_text)
        
        return {
            "success": True,
            "data": parsed_result.dict(),
            "graded_at": "grading_agent",
            "model_used": self.model,
            "knowledge_model_used": self.knowledge_model
        }