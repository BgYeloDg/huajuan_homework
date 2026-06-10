"""
文档向量化智能体模块

自动解析上传的文档（PDF/DOCX/TXT），提取文本内容并构建 FAISS 向量索引，
使文档内容可被 RAG 检索。支持智能分块和增量索引更新。
"""

import os
import json
import hashlib
from datetime import datetime
from typing import List, Dict, Optional
from langchain_core.prompts import PromptTemplate
from utils.llm_client import LLMClient
from utils.rag_utils import RAGRetriever

# 尝试导入文档解析库
try:
    import PyPDF2
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    from docx import Document as DocxDocument
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


class VectorizationAgent:
    """
    文档向量化智能体 (P0 优先级)

    负责自动解析上传的教学文档，智能分块，调用 Embedding API 生成向量，
    并写入 FAISS 索引，使文档内容可被 RAG 检索。
    支持 PDF、DOCX、TXT 格式。

    对应 PRD 附录 D-1/D-2 尚未完成的功能。
    """

    def __init__(self, rag_retriever=None):
        self.llm_client = LLMClient()
        self.rag_retriever = rag_retriever or RAGRetriever()
        _default = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.model = os.environ.get('VECTORIZATION_MODEL', _default)
        self.chunk_size = 500  # 每个文本块的目标字数
        self.chunk_overlap = 100  # 文本块之间的重叠字数
        self._progress_tracker: Dict[str, Dict] = {}  # D-13: 向量化进度追踪

        self.chunk_prompt = PromptTemplate(
            template="你是一个文本处理专家。请将以下教学文档内容按语义边界分割成小段落，每段不超过500字，保留完整的知识点。\n\n文档内容：\n{content}\n\n请将内容按知识点边界分割，用 --- 分隔每个段落，每个段落不超过500字。",
            input_variables=["content"]
        )

    def parse_file(self, file_path: str) -> Dict:
        """
        解析上传的文档文件，提取纯文本

        Args:
            file_path: 文档文件路径

        Returns:
            包含文本内容和元信息的字典
        """
        if not os.path.exists(file_path):
            return {"success": False, "error": f"文件不存在: {file_path}"}

        file_name = os.path.basename(file_path)
        file_ext = os.path.splitext(file_name)[1].lower()

        try:
            if file_ext == '.txt':
                text = self._parse_txt(file_path)
            elif file_ext == '.pdf':
                text = self._parse_pdf(file_path)
            elif file_ext == '.docx':
                text = self._parse_docx(file_path)
            else:
                return {"success": False, "error": f"不支持的文件格式: {file_ext}"}

            if not text or len(text.strip()) < 10:
                return {"success": False, "error": "文档内容为空或过短"}

            return {
                "success": True,
                "text": text,
                "file_name": file_name,
                "file_type": file_ext.replace('.', ''),
                "char_count": len(text),
                "word_count": len(text.split())
            }
        except Exception as e:
            return {"success": False, "error": f"文档解析失败: {str(e)}"}

    def _parse_txt(self, file_path: str) -> str:
        """解析 TXT 文本文件"""
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()

    def _parse_pdf(self, file_path: str) -> str:
        """解析 PDF 文件"""
        if not PDF_AVAILABLE:
            return self._llm_parse_pdf(file_path)

        text_parts = []
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        return '\n'.join(text_parts)

    def _llm_parse_pdf(self, file_path: str) -> str:
        """当 PyPDF2 不可用时，尝试读取 PDF 原始文本（降级方案）"""
        try:
            with open(file_path, 'rb') as f:
                raw = f.read()
            # 尝试从二进制中提取可读文本
            text = raw.decode('utf-8', errors='ignore')
            # 过滤掉太多乱码的内容
            clean_chars = sum(1 for c in text if c.isprintable() or c in '\n\r\t')
            if clean_chars / max(len(text), 1) < 0.3:
                return ""
            return text
        except:
            return ""

    def _parse_docx(self, file_path: str) -> str:
        """解析 DOCX 文件"""
        if not DOCX_AVAILABLE:
            return ""

        doc = DocxDocument(file_path)
        text_parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)
        return '\n'.join(text_parts)

    def smart_chunk(self, text: str, use_llm: bool = True) -> List[str]:
        """
        智能分块：将长文本按语义边界分割成小块

        Args:
            text: 待分块的长文本
            use_llm: 是否使用 LLM 辅助语义分块

        Returns:
            文本块列表
        """
        if len(text) <= self.chunk_size:
            return [text]

        if use_llm and len(text) <= 3000:
            return self._llm_chunk(text)

        return self._rule_chunk(text)

    def _llm_chunk(self, text: str) -> List[str]:
        """使用 LLM 进行语义分块"""
        try:
            prompt_text = self.chunk_prompt.format(content=text)
            messages = [
                {"role": "system", "content": "你是一个文本处理专家，擅长按语义边界对教学文档进行分块。"},
                {"role": "user", "content": prompt_text}
            ]
            response = self.llm_client.chat(messages, model=self.model)
            result = response.choices[0].message.content

            chunks = [c.strip() for c in result.split('---') if c.strip()]
            return chunks if chunks else [text]
        except:
            return self._rule_chunk(text)

    def _rule_chunk(self, text: str) -> List[str]:
        """基于规则的固定大小滑动窗口分块"""
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            # 尝试在换行符处截断
            if end < len(text):
                newline_pos = text.rfind('\n', start, end)
                period_pos = text.rfind('。', start, end)
                best_pos = max(newline_pos, period_pos)
                if best_pos > start + self.chunk_size // 2:
                    end = best_pos + 1
            chunks.append(text[start:end])
            start = end - self.chunk_overlap
        return chunks

    def vectorize(self, file_path: str, doc_id: str = None, category: str = "") -> Dict:
        """
        完整向量化流程：解析 → 分块 → 向量化 → 存索引

        Args:
            file_path: 文档文件路径
            doc_id: 文档 ID（可选，用于追踪）
            category: 文档分类（如"数学"/"物理"）

        Returns:
            向量化结果
        """
        doc_key = doc_id or "unknown"
        self._progress_tracker[doc_key] = {"progress": 0, "message": "开始解析文档...", "started_at": datetime.now().isoformat()}

        # 步骤1：解析文档
        self._progress_tracker[doc_key].update({"progress": 10, "message": "正在解析文档..."})
        parse_result = self.parse_file(file_path)
        if not parse_result.get("success"):
            self._progress_tracker[doc_key].update({"progress": 0, "message": f"解析失败: {parse_result.get('error', '未知错误')}"})
            return parse_result

        text = parse_result["text"]
        self._progress_tracker[doc_key].update({"progress": 30, "message": "正在智能分块..."})
        chunks = self.smart_chunk(text)

        # 步骤2：为每个文本块生成元信息
        self._progress_tracker[doc_key].update({"progress": 50, "message": f"生成 {len(chunks)} 个文本块..."})
        chunk_docs = []
        for i, chunk in enumerate(chunks):
            chunk_id = hashlib.md5(f"{doc_id}_{i}_{chunk[:20]}".encode()).hexdigest()[:16]
            metadata = f"[类别:{category}] [文档:{os.path.basename(file_path)}] [块:{i+1}/{len(chunks)}]"
            chunk_docs.append(f"{metadata}\n{chunk}")

        # 步骤3：保存为临时 JSON 文件供 FAISS 索引
        self._progress_tracker[doc_key].update({"progress": 65, "message": "正在保存文本块..."})
        temp_dir = os.path.join(os.path.dirname(file_path), '..', 'science_datebase')
        temp_dir = os.path.abspath(temp_dir)
        os.makedirs(temp_dir, exist_ok=True)

        chunk_file = os.path.join(temp_dir, f"doc_{doc_id or 'temp'}_chunks.json")
        with open(chunk_file, 'w', encoding='utf-8') as f:
            json.dump(chunk_docs, f, ensure_ascii=False)

        # 步骤4：重建 FAISS 索引（包含新文档）
        self._progress_tracker[doc_key].update({"progress": 80, "message": "正在构建向量索引..."})
        try:
            self.rag_retriever._build_index()
            index_rebuilt = True
        except Exception as e:
            index_rebuilt = False
            print(f"FAISS 索引重建失败: {e}")

        self._progress_tracker[doc_key].update({"progress": 100, "message": "向量化完成", "completed_at": datetime.now().isoformat()})

        return {
            "success": True,
            "doc_id": doc_id,
            "file_name": parse_result["file_name"],
            "file_type": parse_result["file_type"],
            "char_count": parse_result["char_count"],
            "word_count": parse_result["word_count"],
            "chunk_count": len(chunks),
            "chunks": chunk_docs,
            "index_rebuilt": index_rebuilt,
            "status": "vectorized" if index_rebuilt else "vectorize_failed"
        }

    def batch_vectorize(self, file_paths: List[str], category: str = "") -> List[Dict]:
        """
        批量向量化多个文档

        Args:
            file_paths: 文档路径列表
            category: 文档分类

        Returns:
            各文档的向量化结果列表
        """
        results = []
        for fp in file_paths:
            result = self.vectorize(fp, category=category)
            results.append(result)
        return results

    def get_index_stats(self) -> Dict:
        """获取当前 FAISS 索引统计信息"""
        try:
            if self.rag_retriever.index:
                return {
                    "total_documents": len(self.rag_retriever.documents),
                    "index_size": self.rag_retriever.index.ntotal,
                    "dimension": self.rag_retriever.index.d,
                    "status": "active"
                }
        except:
            pass
        return {"total_documents": 0, "index_size": 0, "dimension": 0, "status": "inactive"}

    def get_progress(self, doc_id: str) -> Dict:
        """
        获取指定文档的向量化进度 (D-13)

        Args:
            doc_id: 文档 ID

        Returns:
            进度信息，包含 progress(0-100) 和 message
        """
        if doc_id in self._progress_tracker:
            info = self._progress_tracker[doc_id]
            # 如果已完成，清理进度记录
            if info.get("progress", 0) >= 100:
                result = dict(info)
                # 保留一段时间后清理
                return result
            return info
        return {"progress": 0, "message": "无进度信息，请先触发向量化"}
