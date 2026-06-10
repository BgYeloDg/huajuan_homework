"""
错误分析智能体模块

分析学生作业批改结果，识别错误类型（概念混淆、计算失误等），
生成错误分布统计和个性化改进建议。支持LLM分析和默认规则分析两种模式。
"""

import os
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from utils.llm_client import LLMClient

class ErrorAnalysis(BaseModel):
    """单题错误分析结果"""
    error_type: str = Field(description="错误类型：概念混淆、计算失误、逻辑断层、审题不清、正确无误")
    error_reason: str = Field(description="错误原因")
    correct_method: str = Field(description="正确方法")
    suggestion: str = Field(description="改进建议")
    related_knowledge: List[Dict] = Field(description="相关知识点")
    confidence: float = Field(description="分析置信度")

class QuestionAnalysis(BaseModel):
    """单题完整分析"""
    question_id: str = Field(description="题目ID")
    question_type: str = Field(description="题目类型")
    analysis: ErrorAnalysis = Field(description="错误分析")

class AnalysisResult(BaseModel):
    """完整分析结果"""
    total_questions: int = Field(description="题目总数")
    correct_count: int = Field(description="正确数量")
    wrong_count: int = Field(description="错误数量")
    error_distribution: Dict[str, int] = Field(description="错误分布")
    questions: List[QuestionAnalysis] = Field(description="各题分析")
    overall_suggestion: str = Field(description="总体建议")

class AnalysisAgent:
    """
    错误分析智能体
    
    负责深入分析学生作业批改结果，识别每道题的错误类型和原因，
    生成错误分布统计报告，并提供针对性的改进建议。
    当LLM解析失败时，会自动降级为默认规则分析模式。
    """
    
    def __init__(self):
        """初始化分析智能体，配置LLM客户端和提示词模板"""
        self.llm_client = LLMClient()
        self.parser = PydanticOutputParser(pydantic_object=AnalysisResult)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('ANALYSIS_MODEL', _default)
        
        self.prompt = PromptTemplate(
            template="你是一个专业的作业错误分析专家。请根据以下批改结果进行深入分析。\n\n批改结果：\n{grading_details}\n\n知识背景：\n{knowledge_context}\n\n请分析每个题目的错误类型、原因，并给出改进建议。\n\n{format_instructions}",
            input_variables=["grading_details", "knowledge_context"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
    
    def analyze(self, grading_details: List[Dict], knowledge_context: str = "") -> dict:
        """
        执行错误分析
        
        Args:
            grading_details: 批改详情列表，每项包含题目信息、学生答案、得分等
            knowledge_context: 相关知识背景，用于辅助分析
            
        Returns:
            包含分析结果的字典：success字段标识成功，data字段为分析详情
        """
        # 构建结构化批改文本
        grading_text = ""
        for i, detail in enumerate(grading_details):
            grading_text += f"【题目{i+1}】\n"
            grading_text += f"类型：{detail.get('question_type', '未知')}\n"
            grading_text += f"题目：{detail.get('question_content', '')}\n"
            grading_text += f"学生答案：{detail.get('student_answer', '')}\n"
            grading_text += f"正确答案：{detail.get('correct_answer', '')}\n"
            grading_text += f"得分：{detail.get('earned_score', 0)}/{detail.get('score', 10)}\n"
            grading_text += f"评语：{detail.get('comments', '')}\n\n"
        
        # 调用LLM进行错误分析
        prompt_text = self.prompt.format(
            grading_details=grading_text,
            knowledge_context=knowledge_context
        )
        
        messages = [
            {"role": "system", "content": "你是一个专业的作业错误分析专家，擅长分析学生错误并提供针对性改进建议。"},
            {"role": "user", "content": prompt_text}
        ]
        
        response = self.llm_client.chat(messages, model=self.model)
        result_text = response.choices[0].message.content
        
        # 解析LLM返回的结构化结果，失败时降级为默认分析
        try:
            parsed_result = self.parser.parse(result_text)
        except:
            parsed_result = self._create_default_analysis(grading_details)
        
        return {
            "success": True,
            "data": parsed_result.dict(),
            "analyzed_at": "analysis_agent",
            "model_used": self.model
        }
    
    def _create_default_analysis(self, grading_details: List[Dict]) -> AnalysisResult:
        """
        创建默认分析结果（LLM解析失败时的降级方案）
        
        根据得分判定是否正确：满分=正确，否则归类为"概念混淆"
        """
        questions = []
        error_dist = {"概念混淆": 0, "计算失误": 0, "逻辑断层": 0, "审题不清": 0, "正确无误": 0}
        
        correct_count = 0
        for i, detail in enumerate(grading_details):
            earned = detail.get('earned_score', 0)
            total = detail.get('score', 10)
            
            if earned == total:
                error_type = "正确无误"
                error_dist["正确无误"] += 1
                correct_count += 1
            else:
                error_type = "概念混淆"
                error_dist["概念混淆"] += 1
            
            questions.append(QuestionAnalysis(
                question_id=str(i+1),
                question_type=detail.get('question_type', '计算题'),
                analysis=ErrorAnalysis(
                    error_type=error_type,
                    error_reason="",
                    correct_method="",
                    suggestion="",
                    related_knowledge=[],
                    confidence=0.8
                )
            ))
        
        return AnalysisResult(
            total_questions=len(grading_details),
            correct_count=correct_count,
            wrong_count=len(grading_details) - correct_count,
            error_distribution=error_dist,
            questions=questions,
            overall_suggestion="请根据错题进行针对性复习"
        )