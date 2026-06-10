import os
import json
import faiss
import numpy as np
import hashlib
from typing import List, Dict, Optional
from openai import OpenAI
from dotenv import load_dotenv
import difflib
import re

load_dotenv()

class RAGRetriever:
    def __init__(self):
        self.siliconflow_client = OpenAI(
            api_key=os.environ.get('SILICONFLOW_API_KEY'),
            base_url=os.environ.get('SILICONFLOW_BASE_URL', 'https://api.siliconflow.cn/v1'),
            timeout=30.0,
            max_retries=2,
        )
        self.embedding_model = os.environ.get('EMBEDDING_MODEL', 'BAAI/bge-large-zh-v1.5')
        self.database_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'science_datebase'))
        self.index_path = os.path.abspath(os.path.join(self.database_dir, 'faiss_index.index'))
        self.documents_path = os.path.abspath(os.path.join(self.database_dir, 'documents.json'))
        
        self.index = None
        self.documents = []
        self.documents_meta: List[Dict] = []  # 带元数据的文档列表
        try:
            self._load_or_build_index()
        except Exception as e:
            print(f"WARNING: Failed to load/build FAISS index: {e}")
            print("RAG search will be unavailable, but the server will continue to run.")
            self.index = faiss.IndexFlatL2(1024)
            self.documents = []
    
    def _load_json_files(self) -> List[str]:
        all_texts = []
        
        for root, dirs, files in os.walk(self.database_dir):
            for file in files:
                if file.endswith('.json'):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                            text = self._extract_text_from_json(data)
                            if text:
                                all_texts.append(text)
                    except Exception as e:
                        print(f"Error loading {file_path}: {e}")
        
        return all_texts
    
    def _extract_text_from_json(self, data: Dict) -> str:
        texts = []
        
        def extract(obj, prefix=""):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    extract(value, f"{prefix}{key}: ")
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    extract(item, f"{prefix}[{i}]: ")
            elif isinstance(obj, str):
                texts.append(f"{prefix}{obj}")
        
        extract(data)
        return "\n".join(texts)
    
    def _get_embedding(self, text: str) -> List[float]:
        try:
            max_chars = 350
            text = text[:max_chars]
            
            response = self.siliconflow_client.embeddings.create(
                model=self.embedding_model,
                input=text,
                encoding_format="float"
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"Embedding API error for text of length {len(text)}: {e}")
            return []
    
    def _build_index(self):
        print("Building FAISS index...")
        self.documents = self._load_json_files()
        
        if not self.documents:
            print("No documents found in database")
            self.index = faiss.IndexFlatL2(1024)
            return
        
        embeddings = []
        for doc in self.documents:
            embedding = self._get_embedding(doc)
            if embedding:
                embeddings.append(embedding)
        
        if embeddings:
            self.index = faiss.IndexFlatL2(len(embeddings[0]))
            self.index.add(np.array(embeddings).astype('float32'))
            # 使用 numpy 文件 I/O 来序列化，兼容 FAISS 1.14.x
            try:
                index_array = faiss.serialize_index(self.index)  # 返回 np.ndarray
                if isinstance(index_array, np.ndarray):
                    with open(self.index_path, 'wb') as f:
                        f.write(index_array.tobytes())
                else:
                    with open(self.index_path, 'wb') as f:
                        f.write(index_array)
            except Exception as write_err:
                print(f"Failed to save FAISS index to disk: {write_err}")
            
            with open(self.documents_path, 'w', encoding='utf-8') as f:
                json.dump(self.documents, f, ensure_ascii=False)
            
            print(f"FAISS index built with {len(embeddings)} documents (out of {len(self.documents)})")
        else:
            self.index = faiss.IndexFlatL2(1024)
            print("Warning: No embeddings created, using fallback search")
    
    def _load_or_build_index(self):
        if os.path.exists(self.index_path) and os.path.exists(self.documents_path):
            try:
                # 使用 numpy 数组加载序列化的索引，兼容 FAISS 1.14.x
                with open(self.index_path, 'rb') as f:
                    index_bytes = f.read()
                self.index = faiss.deserialize_index(np.frombuffer(index_bytes, dtype=np.uint8))
                with open(self.documents_path, 'r', encoding='utf-8') as f:
                    self.documents = json.load(f)
                print(f"Loaded FAISS index with {len(self.documents)} documents")
            except Exception as e:
                print(f"Error loading index: {e}, rebuilding...")
                self._build_index()
        else:
            self._build_index()
    
    def _fallback_search(self, query: str, top_k: int = 3) -> List[Dict]:
        results = []
        for i, doc in enumerate(self.documents):
            similarity = difflib.SequenceMatcher(None, query, doc).ratio()
            if similarity > 0.1:
                results.append({
                    "content": doc,
                    "distance": 1 - similarity,
                    "index": i
                })
        
        results.sort(key=lambda x: x["distance"])
        return results[:top_k]
    
    def search(self, query: str, top_k: int = 3) -> List[Dict]:
        if not self.documents:
            return []
        
        if self.index is None or self.index.ntotal == 0:
            return self._fallback_search(query, top_k)
        
        query_embedding = self._get_embedding(query)
        if not query_embedding:
            return self._fallback_search(query, top_k)
        
        query_array = np.array([query_embedding]).astype('float32')
        distances, indices = self.index.search(query_array, top_k)
        
        results = []
        for i in range(top_k):
            idx = indices[0][i]
            if idx < len(self.documents):
                results.append({
                    "content": self.documents[idx],
                    "distance": float(distances[0][i]),
                    "index": int(idx)
                })
        
        return results
    
    # ==================== 增强文档加载（每个 JSON 条目独立为文档） ====================

    def _load_documents_with_metadata(self) -> List[Dict]:
        """将 science_datebase 中每个 JSON 条目录入为独立文档（带元数据）"""
        docs = []
        for root, dirs, files in os.walk(self.database_dir):
            for file in files:
                if file.endswith('.json'):
                    file_path = os.path.join(root, file)
                    if 'faiss_index' in file_path or 'documents.json' in file_path:
                        continue
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        rel_path = os.path.relpath(file_path, self.database_dir).replace('\\', '/')
                        parts = rel_path.split('/')
                        category = parts[0] if len(parts) > 0 else ""
                        subcategory = parts[1] if len(parts) > 1 else ""
                        items = data if isinstance(data, list) else [data]
                        for item in items:
                            if not isinstance(item, dict):
                                continue
                            title = item.get('title', item.get('file_name', item.get('id', '')))
                            content = item.get('content', '')
                            if isinstance(content, list):
                                content = '\n'.join([str(c) for c in content])
                            content = str(content).strip()
                            if not content:
                                continue
                            doc_id = item.get('id', f"doc_{hashlib.md5(content[:50].encode()).hexdigest()[:10]}")
                            docs.append({
                                'doc_id': str(doc_id),
                                'title': str(title),
                                'content': content,
                                'category': category,
                                'subcategory': subcategory,
                                'subject': item.get('subject', '管理科学与应用'),
                                'source_file': file_path,
                                'content_preview': content[:300]
                            })
                    except Exception as e:
                        print(f"Error loading metadata from {file_path}: {e}")
        print(f"Loaded {len(docs)} documents with metadata from science_datebase")
        return docs

    def get_categories(self) -> Dict:
        """扫描 science_datebase 目录结构，返回学科分类树"""
        self.documents_meta = self._load_documents_with_metadata()
        tree = {}
        for doc in self.documents_meta:
            cat = doc['category']
            subcat = doc['subcategory']
            if cat not in tree:
                tree[cat] = {'name': cat, 'subcategories': {}, 'count': 0}
            tree[cat]['count'] += 1
            if subcat not in tree[cat]['subcategories']:
                tree[cat]['subcategories'][subcat] = {'name': subcat, 'count': 0, 'topics': []}
            tree[cat]['subcategories'][subcat]['count'] += 1
            # 收集不重复的主题
            if doc['title'] not in tree[cat]['subcategories'][subcat]['topics']:
                tree[cat]['subcategories'][subcat]['topics'].append(doc['title'])
        
        result = {
            'success': True,
            'total_documents': len(self.documents_meta),
            'categories': []
        }
        for cat_name, cat_info in sorted(tree.items()):
            cat_entry = {
                'name': cat_name,
                'count': cat_info['count'],
                'subcategories': []
            }
            for sub_name, sub_info in sorted(cat_info['subcategories'].items()):
                cat_entry['subcategories'].append({
                    'name': sub_name,
                    'count': sub_info['count'],
                    'topic_count': len(sub_info['topics']),
                    'sample_topics': sub_info['topics'][:5]
                })
            result['categories'].append(cat_entry)
        return result

    def get_knowledge_list(self, category: str = None, subcategory: str = None, keyword: str = None,
                           page: int = 1, page_size: int = 20) -> Dict:
        """获取知识文档列表（分页+筛选）"""
        if not self.documents_meta:
            self.documents_meta = self._load_documents_with_metadata()
        
        filtered = list(self.documents_meta)
        if category:
            filtered = [d for d in filtered if d['category'] == category]
        if subcategory:
            filtered = [d for d in filtered if d['subcategory'] == subcategory]
        if keyword:
            kw = keyword.lower()
            filtered = [d for d in filtered if kw in d['title'].lower() or kw in d['content'][:500].lower()]
        
        total = len(filtered)
        start = (page - 1) * page_size
        end = start + page_size
        items = filtered[start:end]
        
        return {
            'success': True,
            'data': {
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': max(1, (total + page_size - 1) // page_size),
                'items': [{
                    'doc_id': d['doc_id'],
                    'title': d['title'],
                    'category': d['category'],
                    'subcategory': d['subcategory'],
                    'subject': d['subject'],
                    'content_preview': d['content_preview'],
                    'content_length': len(d['content'])
                } for d in items]
            }
        }

    def get_knowledge_detail(self, doc_id: str) -> Optional[Dict]:
        """获取单个知识文档的完整内容"""
        if not self.documents_meta:
            self.documents_meta = self._load_documents_with_metadata()
        for doc in self.documents_meta:
            if doc['doc_id'] == doc_id:
                return {
                    'success': True,
                    'data': {
                        'doc_id': doc['doc_id'],
                        'title': doc['title'],
                        'content': doc['content'],
                        'category': doc['category'],
                        'subcategory': doc['subcategory'],
                        'subject': doc['subject']
                    }
                }
        return None

    def search_enhanced(self, query: str, top_k: int = 5, use_faiss: bool = True) -> Dict:
        """
        增强搜索：FAISS 语义搜索 + 关键词后备搜索
        返回带元数据的结构化结果
        """
        results = []
        keywords = query.strip().split()
        
        # 1. FAISS 语义搜索
        if use_faiss and self.index and self.index.ntotal > 0:
            faiss_results = self.search_with_retry(query, top_k)
            for r in faiss_results:
                results.append({
                    'content': r['content'],
                    'distance': r.get('distance', 1.0),
                    'source': 'faiss',
                    'doc_id': '',
                    'title': '',
                    'category': '',
                })
        
        # 2. 关键词匹配（后备/补充）
        if not self.documents_meta:
            self.documents_meta = self._load_documents_with_metadata()
        
        keyword_matches = []
        if results:  # FAISS 有结果时仅做补充
            for doc in self.documents_meta:
                score = sum(1 for kw in keywords if kw.lower() in doc['content'][:1000].lower())
                if score > 0:
                    keyword_matches.append({
                        'content': doc['content_preview'],
                        'distance': 1.0 - (score / len(keywords)),
                        'source': 'keyword',
                        'doc_id': doc['doc_id'],
                        'title': doc['title'],
                        'category': f"{doc['category']}/{doc['subcategory']}",
                    })
            keyword_matches.sort(key=lambda x: x['distance'])
            seen = set()
            unique_results = []
            for r in results + keyword_matches:
                key = r['content'][:100]
                if key not in seen:
                    seen.add(key)
                    unique_results.append(r)
            results = unique_results[:top_k]
        else:  # FAISS 无结果，纯关键词搜索
            for doc in self.documents_meta:
                score = sum(1 for kw in keywords if kw.lower() in doc['content'][:2000].lower())
                if score > 0:
                    keyword_matches.append({
                        'content': doc['content'][:500],
                        'distance': 1.0 - (score / max(len(keywords), 1)),
                        'source': 'keyword',
                        'doc_id': doc['doc_id'],
                        'title': doc['title'],
                        'category': f"{doc['category']}/{doc['subcategory']}",
                    })
            keyword_matches.sort(key=lambda x: x['distance'])
            results = keyword_matches[:top_k * 2]
        
        return {
            'success': True,
            'data': {
                'query': query,
                'total_hits': len(results),
                'results': [{
                    'rank': i + 1,
                    'doc_id': r.get('doc_id', ''),
                    'title': r.get('title', ''),
                    'category': r.get('category', ''),
                    'snippet': r['content'][:400],
                    'full_content': r['content'],
                    'relevance': round(1.0 - r['distance'], 3) if r['distance'] else 0,
                    'source': r.get('source', 'unknown')
                } for i, r in enumerate(results)]
            }
        }

    def search_with_retry(self, query: str, top_k: int = 3, max_retries: int = 2) -> List[Dict]:
        try:
            return self.search(query, top_k)
        except Exception as e:
            print(f"Search failed: {e}, rebuilding index...")
            self._build_index()
            for _ in range(max_retries):
                try:
                    return self.search(query, top_k)
                except Exception as retry_e:
                    print(f"Retry failed: {retry_e}")
            return []