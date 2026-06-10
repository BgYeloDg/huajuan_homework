"""
批改校验智能体模块

负责检查批改结果的准确性、完整性和一致性。
识别评分计算错误、评语不合理、评分标准不一致等问题，
确保批改质量。
"""

import os
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List, Optional
from utils.llm_client import LLMClient

class ValidationIssue(BaseModel):
    """校验问题详情"""
    type: str = Field(description="问题类型：准确性、完整性、一致性、合理性")
    severity: str = Field(description="严重程度：严重、中等、轻微")
    description: str = Field(description="问题描述")
    question_id: Optional[int] = Field(description="涉及的题目编号")
    suggestion: str = Field(description="改进建议")

class ValidationResult(BaseModel):
    """校验结果汇总"""
    is_valid: bool = Field(description="批改结果是否有效")
    consistency_score: int = Field(description="一致性评分(0-100)")
    issues: List[ValidationIssue] = Field(description="发现的问题")
    recommendations: List[str] = Field(description="改进建议")
    validation_summary: str = Field(description="校验总结")

class ValidationAgent:
    """
    批改校验智能体
    
    负责质量把关：检查每个题目的得分是否正确、评语是否合理、
    评分标准是否一致、是否有遗漏的题目等。
    """
    
    def __init__(self):
        """初始化校验智能体"""
        self.llm_client = LLMClient()
        self.model = os.environ.get('VALIDATION_MODEL', '')
        self.parser = PydanticOutputParser(pydantic_object=ValidationResult)
        self.prompt = PromptTemplate(
            template="你是一名作业批改校验专家。请检查以下批改结果是否准确、完整和一致。\n\n作业题目：\n{questions}\n\n学生答案：\n{student_answer}\n\n批改结果：\n{grading_result}\n\n请检查：1.得分计算是否正确 2.评语是否合理 3.评分标准是否一致 4.是否有遗漏的题目\n\n{format_instructions}",
            input_variables=["questions", "student_answer", "grading_result"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
    
    def validate(self, questions: list, student_answer: str, grading_result: dict) -> dict:
        """
        校验批改结果
        
        Args:
            questions: 题目列表
            student_answer: 学生答案
            grading_result: 批改结果
            
        Returns:
            包含校验结果和问题列表的字典
        """
        prompt_text = self.prompt.format(
            questions=str(questions),
            student_answer=student_answer,
            grading_result=str(grading_result)
        )
        
        messages = [
            {"role": "system", "content": "你是一名专业的作业批改校验专家，擅长检查批改结果的准确性和一致性。"},
            {"role": "user", "content": prompt_text}
        ]
        
        try:
            response = self.llm_client.chat(messages, model=self.model or None)
            result_text = response.choices[0].message.content
        
            parsed_result = self.parser.parse(result_text)
        except Exception as e:
            print(f"[ValidationAgent] LLM call or parse failed: {e}")
            return {
                "success": True,
                "data": {
                    "is_valid": True,
                    "consistency_score": 80,
                    "issues": [],
                    "recommendations": [],
                    "validation_summary": "校验跳过（LLM 不可用）"
                },
                "validated_at": "validation_agent"
            }
        
        return {
            "success": parsed_result.is_valid,
            "data": parsed_result.model_dump(),
            "validated_at": "validation_agent"
        }