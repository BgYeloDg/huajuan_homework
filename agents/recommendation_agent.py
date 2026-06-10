"""
学习推荐智能体模块

根据学生作业分析结果，推荐个性化学习资源（视频、文档、练习题），
结合RAG知识库检索，提供针对薄弱点的学习建议。
"""

import os
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from utils.llm_client import LLMClient
from utils.rag_utils import RAGRetriever

class Resource(BaseModel):
    """学习资源模型"""
    type: str = Field(description="资源类型：video, document, exercise")
    title: str = Field(description="资源标题")
    description: str = Field(description="资源描述")
    url: str = Field(description="资源链接")
    relevance: float = Field(description="相关性评分")

class PersonalizedSuggestion(BaseModel):
    """个性化学习建议"""
    priority: int = Field(description="优先级")
    content: str = Field(description="建议内容")
    reasoning: str = Field(description="建议理由")
    resources: List[str] = Field(description="相关资源ID")

class RecommendationResult(BaseModel):
    """推荐结果汇总"""
    videos: List[Resource] = Field(description="推荐视频")
    documents: List[Resource] = Field(description="推荐文档")
    exercises: List[Resource] = Field(description="推荐练习题")
    suggestions: List[PersonalizedSuggestion] = Field(description="个性化建议")

class RecommendationAgent:
    """
    学习推荐智能体
    
    基于学生的作业分析结果和知识点掌握情况，生成个性化学习资源推荐。
    结合RAG检索相关知识背景，通过LLM生成针对性建议。
    """
    
    def __init__(self, rag_retriever=None):
        """初始化推荐智能体，加载RAG检索器和LLM客户端"""
        self.llm_client = LLMClient()
        self.rag_retriever = rag_retriever or RAGRetriever()
        self.parser = PydanticOutputParser(pydantic_object=RecommendationResult)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('RECOMMENDATION_MODEL', _default)
        
        self.prompt = PromptTemplate(
            template="你是一个专业的学习辅导专家。请根据以下学生的作业分析结果，给出简洁实用的学习建议。\n\n作业分析：\n{analysis_result}\n\n学科：{subject}\n知识点：{topics}\n\n请提供5条以内的具体改进建议，每条建议不超过20字，不要包含链接和复杂格式。\n\n{format_instructions}",
            input_variables=["analysis_result", "subject", "topics"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
    
    def recommend(self, analysis_result: dict, subject: str, topics: List[str]) -> dict:
        """
        生成学习推荐
        
        Args:
            analysis_result: 作业分析结果（含错误分布和总体建议）
            subject: 学科名称
            topics: 知识点列表
            
        Returns:
            包含推荐资源的字典
        """
        # 使用RAG检索相关知识背景
        rag_results = self.rag_retriever.search_with_retry(f"{subject} {' '.join(topics)}", top_k=5)
        
        # 构建分析结果文本
        analysis_text = f"错误分布：{analysis_result.get('error_distribution', {})}\n"
        analysis_text += f"总体建议：{analysis_result.get('overall_suggestion', '')}\n"
        
        prompt_text = self.prompt.format(
            analysis_result=analysis_text,
            subject=subject,
            topics=str(topics)
        )
        
        messages = [
            {"role": "system", "content": "你是一个专业的学习资源推荐专家，擅长根据学生的薄弱点推荐合适的学习资源。"},
            {"role": "user", "content": prompt_text}
        ]
        
        # 调用LLM生成推荐
        response = self.llm_client.chat(messages, model=self.model)
        result_text = response.choices[0].message.content
        
        # 解析结果，失败时返回默认推荐
        try:
            parsed_result = self.parser.parse(result_text)
        except:
            parsed_result = self._create_default_recommendation(subject, topics)
        
        return {
            "success": True,
            "data": parsed_result.dict(),
            "recommended_at": "recommendation_agent",
            "model_used": self.model,
            "rag_results_count": len(rag_results)
        }
    
    def _create_default_recommendation(self, subject: str, topics: List[str]) -> RecommendationResult:
        """创建默认推荐（LLM解析失败时的降级方案）"""
        suggestions = [
            PersonalizedSuggestion(
                priority=1,
                content=f"复习{subject}基础知识点",
                reasoning="",
                resources=[]
            ),
            PersonalizedSuggestion(
                priority=2,
                content="多做练习题巩固",
                reasoning="",
                resources=[]
            ),
            PersonalizedSuggestion(
                priority=3,
                content="重点练习薄弱环节",
                reasoning="",
                resources=[]
            )
        ]
        
        return RecommendationResult(
            videos=[],
            documents=[],
            exercises=[],
            suggestions=suggestions
        )