"""
RAG检索功能测试脚本

测试FAISS知识库的初始化、索引加载和检索功能。
用于验证知识库构建是否成功，以及检索结果的准确性。
"""

from utils.rag_utils import RAGRetriever
import traceback

try:
    # 初始化RAG检索器（会自动加载或构建FAISS索引）
    r = RAGRetriever()
    print('Init successful')
    print('Documents count:', len(r.documents))
    
    # 使用测试查询进行检索
    res = r.search('人工智能')
    print('Search results:', len(res))
    
    # 逐条打印检索结果的距离评分和内容预览
    for i, result in enumerate(res):
        print(f'\n=== Result {i+1} ===')
        print(f'Distance: {result["distance"]:.4f}')  # 距离越小越相关
        print(f'Content preview: {result["content"][:200]}...')
    
except Exception as e:
    traceback.print_exc()