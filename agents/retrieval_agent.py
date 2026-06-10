"""
知识检索智能体模块

结合RAG（检索增强生成）技术，根据学科和知识点从本地知识库
检索相关信息，通过LLM生成详细的知识讲解和评分标准。
"""

import os
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List
from utils.llm_client import LLMClient
from utils.rag_utils import RAGRetriever

class KnowledgePoint(BaseModel):
    """知识点详情模型"""
    topic: str = Field(description="知识点名称")
    explanation: str = Field(description="知识点详细解释")
    formula: str = Field(description="相关公式，如无则为空")
    examples: List[str] = Field(description="示例")

class RetrievedKnowledge(BaseModel):
    """检索结果模型"""
    subject: str = Field(description="学科名称")
    topics: List[str] = Field(description="检索到的知识点")
    knowledge_points: List[KnowledgePoint] = Field(description="知识点详情")
    references: List[str] = Field(description="参考资料或标准")

class RetrievalAgent:
    """
    知识检索智能体
    
    负责从FAISS向量知识库检索与当前作业相关的知识点，
    结合LLM生成详细的知识讲解、评分标准和参考示例。
    """
    
    def __init__(self, rag_retriever=None):
        """初始化检索智能体，加载RAG检索器和LLM客户端"""
        self.llm_client = LLMClient()
        self.rag_retriever = rag_retriever or RAGRetriever()  # FAISS向量检索器
        self.parser = PydanticOutputParser(pydantic_object=RetrievedKnowledge)
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('RETRIEVAL_MODEL', _default)
        
        self.prompt = PromptTemplate(
            template="你是一个知识检索专家。根据学科和知识点，结合提供的参考资料，提供详细的知识讲解和评分标准。\n\n参考资料：\n{reference_content}\n\n学科：{subject}\n知识点：{topics}\n\n请提供这些知识点的详细解释、相关公式和评分标准。\n\n{format_instructions}",
            input_variables=["subject", "topics", "reference_content"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
    
    def retrieve_from_rag(self, query: str, top_k: int = 3) -> List[dict]:
        """从RAG知识库检索相关内容"""
        return self.rag_retriever.search_with_retry(query, top_k)
    
    def retrieve(self, subject: str, topics: List[str]) -> dict:
        """
        检索并生成知识讲解
        
        Args:
            subject: 学科名称
            topics: 知识点列表
            
        Returns:
            包含知识详情和检索状态的字典
        """
        # 步骤1：从FAISS向量库检索
        rag_results = self.retrieve_from_rag(f"{subject} {', '.join(topics)}")
        
        if rag_results:
            # 有检索结果：结合RAG内容生成知识讲解
            reference_content = "\n---\n".join([f"【文档{i+1}】\n{r['content']}" for i, r in enumerate(rag_results)])
            
            prompt_text = self.prompt.format(
                subject=subject, 
                topics=str(topics),
                reference_content=reference_content
            )
            
            messages = [
                {"role": "system", "content": "你是一个专业的知识检索专家，擅长结合参考资料提供学科知识和评分标准。"},
                {"role": "user", "content": prompt_text}
            ]
        else:
            # 无检索结果：直接使用LLM的内置知识
            direct_prompt = PromptTemplate(
                template="你是一个知识检索专家。根据学科和知识点，提供详细的知识讲解和评分标准。\n\n学科：{subject}\n知识点：{topics}\n\n请提供这些知识点的详细解释、相关公式和评分标准。",
                input_variables=["subject", "topics"]
            )
            
            prompt_text = direct_prompt.format(
                subject=subject,
                topics=str(topics)
            )
            
            messages = [
                {"role": "system", "content": "你是一个专业的知识检索专家，擅长提供学科知识和评分标准。"},
                {"role": "user", "content": prompt_text}
            ]
        
        # 步骤2：调用LLM生成结构化知识
        response = self.llm_client.chat(messages, model=self.model)
        result_text = response.choices[0].message.content
        
        # 解析结果，失败时返回空知识
        try:
            parsed_result = self.parser.parse(result_text)
        except:
            parsed_result = RetrievedKnowledge(
                subject=subject,
                topics=topics,
                knowledge_points=[],
                references=[]
            )
        
        return {
            "success": True,
            "data": parsed_result.dict(),
            "retrieved_at": "retrieval_agent",
            "rag_results_count": len(rag_results),
            "rag_used": len(rag_results) > 0,
            "model_used": self.model
        }