import weaviate
from typing import List
from FlagEmbedding import FlagModel, FlagReranker
from app.models.schema import DocumentChunk, SearchResult
from app.core.config import settings
from app.core.config_manager import config_manager
import logging
from openai import OpenAI
import httpx

logger = logging.getLogger(__name__)

class VectorService:
    def __init__(self):
        # 1. 连接weaviate
        print(f"Connecting to Weaviate at {settings.WEAVIATE_URL}...")
        try:
            self.client = weaviate.Client(
                url=settings.WEAVIATE_URL,
                timeout_config=(5, 15)  # connection timeout, read timeout
            )
            # 测试连接
            if not self.client.is_live():
                print(f"Warning: Weaviate is not live at {settings.WEAVIATE_URL}")
            else:
                print("Weaviate connected successfully.")
        except Exception as e:
            print(f"Error connecting to Weaviate: {e}")
            self.client = None # Handle gracefully? Or raise?
            
        self.class_name = settings.WEAVIATE_CLASS_NAME

        # 2. 初始化 Schema
        if self.client:
            self._init_schema()

        # 3. 加载配置
        self.update_config()

    def update_config(self):
        """更新配置"""
        self.config = config_manager.get_config()
        self.embedding_client = None
        self.reranker_client = None
        self.local_embedding_model = None
        self.local_reranker = None
        
        # 初始化 Embedding 客户端 (API vs Local)
        if self.config.embedding_api_key and self.config.embedding_base_url:
            print("Initializing Embedding API Client...")
            self.embedding_client = OpenAI(
                api_key=self.config.embedding_api_key,
                base_url=self.config.embedding_base_url
            )
        else:
            # Modified to avoid blocking startup on network issues when API is not configured yet
            print("No API key configured. Skipping local model load to prevent startup hangs. Please configure API in settings.")
            self.local_embedding_model = None
            # try:
            #     self.local_embedding_model = FlagModel(
            #         settings.EMBEDDING_MODEL_NAME,
            #         use_fp16=True,
            #         cache_dir="models"
            #     )
            # except Exception as e:
            #     print(f"Failed to load local embedding model: {e}")
            #     print("Continuing without embedding model. Please configure API settings.")
        
        # 初始化 Rerank (API vs Local)
        # Rerank API 通常不是 OpenAI 标准接口，这里仅记录配置
        if not (self.config.rerank_api_key and self.config.rerank_base_url):
            print("No Rerank API key configured. Skipping local model load. Please configure API in settings.")
            self.local_reranker = None
            # print("Loading Local Reranker Model...")
            # try:
            #     self.local_reranker = FlagReranker(
            #         settings.RERANK_MODEL_NAME,
            #         use_fp16=True,
            #         cache_dir="models"
            #     )
            # except Exception as e:
            #     print(f"Failed to load local reranker model: {e}")
            #     print("Continuing without reranker model. Please configure API settings.")

    def _init_schema(self):
        if not self.client.schema.exists(self.class_name):
            schema = {
                "class": self.class_name,
                "vectorizer": "none",
                "properties": [
                    {"name": "content", "dataType": ["text"]},
                    {"name": "parent_content", "dataType": ["text"]},
                    {"name": "source", "dataType": ["text"]},
                    {"name": "meta_year", "dataType": ["int"]},
                    {"name": "meta_tags", "dataType": ["text[]"]},
                    {"name": "meta_summary", "dataType": ["text"]},
                    {"name": "parent_id", "dataType": ["text"]},
                    {"name": "kb_id", "dataType": ["int"]}
                ]
            }
            self.client.schema.create_class(schema)

    def _get_embedding(self, text: str) -> List[float]:
        """获取向量"""
        if self.embedding_client:
            try:
                # 兼容不同API的返回格式，这里假设是 standard openai format
                response = self.embedding_client.embeddings.create(
                    model=self.config.embedding_model_name,
                    input=text
                )
                return response.data[0].embedding
            except Exception as e:
                print(f"API embedding failed: {e}")
                # Fallback or return empty? For ingest returning empty is bad.
                return []
        elif self.local_embedding_model:
            return self.local_embedding_model.encode(text)
        return []

    async def ingest(self, chunks: List[DocumentChunk]):
        """ 批量入库 """
        if not self.client:
            print("Weaviate client not initialized, skipping ingest.")
            return

        def check_batch_result(results):
            if results is not None:
                for result in results:
                    if 'result' in result and 'errors' in result['result']:
                        if 'error' in result['result']['errors']:
                            print(f"Error adding object: {result['result']['errors']}")

        self.client.batch.configure(
            batch_size=50, 
            callback=check_batch_result,
            num_workers=2
        )

        try:
            with self.client.batch as batch:
                for chunk in chunks:
                    # 计算向量
                    vector = self._get_embedding(chunk.content)
                    if not vector:
                        print(f"Warning: Failed to get embedding for chunk {chunk.chunk_id}")
                        continue

                    properties = chunk.model_dump(exclude = {'chunk_id'})
                    # Ensure kb_id is strictly int for Weaviate
                    if 'kb_id' in properties:
                        properties['kb_id'] = int(properties['kb_id'])

                    batch.add_data_object(
                        data_object = properties,
                        class_name = self.class_name,
                        uuid = chunk.chunk_id,
                        vector = vector
                    )
            print(f"Successfully ingested {len(chunks)} chunks.")
        except Exception as e:
            print(f"Vector ingest failed: {e}")
            # Re-raise to ensure caller knows it failed
            raise e
    
    async def ingest_parent_child(self, parent_chunks: List[DocumentChunk], child_chunks: List[DocumentChunk]):
        """
        批量入库父分块和子分块
        
        参数:
            parent_chunks: 父分块列表
            child_chunks: 子分块列表
        """
        if not self.client:
            print("Weaviate client not initialized, skipping ingest.")
            return
        
        print(f"准备入库 {len(parent_chunks)} 个父分块和 {len(child_chunks)} 个子分块")
        
        # 先入库父分块
        if parent_chunks:
            await self.ingest(parent_chunks)
            print(f"✅ 父分块入库完成: {len(parent_chunks)} 个")
        
        # 再入库子分块
        if child_chunks:
            await self.ingest(child_chunks)
            print(f"✅ 子分块入库完成: {len(child_chunks)} 个")
        
        print(f"🎉 父子分块入库完成，总计 {len(parent_chunks) + len(child_chunks)} 个分块")
    
    async def get_parent_chunk(self, parent_id: str) -> DocumentChunk:
        """
        根据父分块ID获取父分块
        
        参数:
            parent_id: 父分块ID
            
        返回:
            DocumentChunk 对象或 None
        """
        if not self.client:
            print("Weaviate client not initialized.")
            return None
        
        try:
            query = (
                self.client.query
                .get(self.class_name, [
                    "content", 
                    "parent_content", 
                    "source", 
                    "parent_id", 
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "_additional {id}"
                ])
                .with_where({
                    "path": ["_id"],
                    "operator": "Equal",
                    "valueText": parent_id
                })
                .with_limit(1)
            )
            
            response = query.do()
            results = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            if not results:
                print(f"未找到父分块: {parent_id}")
                return None
            
            data = results[0]
            return DocumentChunk(
                chunk_id=data['_additional']['id'],
                parent_id=data.get('parent_id', ''),
                content=data.get('content', ''),
                parent_content=data.get('parent_content', ''),
                source=data.get('source', ''),
                meta_year=data.get('meta_year'),
                meta_tags=data.get('meta_tags', []),
                meta_summary=data.get('meta_summary'),
                kb_id=data.get('kb_id', 0)
            )
            
        except Exception as e:
            print(f"获取父分块失败: {e}")
            return None
    
    async def get_child_chunks_by_parent(self, parent_id: str, limit: int = 20) -> List[DocumentChunk]:
        """
        根据父分块ID获取所有子分块
        
        参数:
            parent_id: 父分块ID
            limit: 返回数量限制
            
        返回:
            子分块列表
        """
        if not self.client:
            print("Weaviate client not initialized.")
            return []
        
        try:
            query = (
                self.client.query
                .get(self.class_name, [
                    "content", 
                    "parent_content", 
                    "source", 
                    "parent_id", 
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "_additional {id}"
                ])
                .with_where({
                    "path": ["parent_id"],
                    "operator": "Equal",
                    "valueText": parent_id
                })
                .with_limit(limit)
            )
            
            response = query.do()
            results = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            chunks = []
            for data in results:
                chunk = DocumentChunk(
                    chunk_id=data['_additional']['id'],
                    parent_id=data.get('parent_id', ''),
                    content=data.get('content', ''),
                    parent_content=data.get('parent_content', ''),
                    source=data.get('source', ''),
                    meta_year=data.get('meta_year'),
                    meta_tags=data.get('meta_tags', []),
                    meta_summary=data.get('meta_summary'),
                    kb_id=data.get('kb_id', 0)
                )
                chunks.append(chunk)
            
            print(f"找到 {len(chunks)} 个子分块 (父ID: {parent_id})")
            return chunks
            
        except Exception as e:
            print(f"获取子分块失败: {e}")
            return []

    async def search(self, query: str, limit: int = None, kb_id: int = None) -> List[SearchResult]:
        search_limit = limit or settings.SEARCH_LIMIT
        
        # 1. 向量化 Query
        query_vec = self._get_embedding(query)
        if not query_vec:
            return []

        try:
            # 2. weaviate 粗排
            query_builder = (
                self.client.query
                .get(self.class_name, ["content", "parent_content", "meta_year", "_additional {id}"])
                .with_hybrid(query = query, vector = query_vec, alpha = 0.7)
                .with_limit(search_limit)
            )

            # 如果有 kb_id 过滤
            if kb_id is not None:
                print(f"Filtering search with kb_id: {kb_id}")
                # 默认尝试 valueInt (对应 schema int)
                query_builder = query_builder.with_where({
                    "path": ["kb_id"],
                    "operator": "Equal",
                    "valueInt": int(kb_id)
                })
            
            response = query_builder.do()
            
            # 错误处理与重试逻辑 (处理 Schema 类型不匹配问题)
            if 'errors' in response:
                error_str = str(response['errors'])
                print(f"Weaviate query error: {response['errors']}")
                
                # 如果提示使用 valueNumber (说明 schema 中 kb_id 是 number 类型而非 int)
                if 'use "valueNumber"' in error_str and kb_id is not None:
                    print("Schema mismatch detected: kb_id is 'number', retrying with valueNumber...")
                    # 重建查询
                    query_builder = (
                        self.client.query
                        .get(self.class_name, ["content", "parent_content", "meta_year", "_additional {id}"])
                        .with_hybrid(query = query, vector = query_vec, alpha = 0.7)
                        .with_limit(search_limit)
                    )
                    query_builder = query_builder.with_where({
                        "path": ["kb_id"],
                        "operator": "Equal",
                        "valueNumber": float(kb_id)
                    })
                    response = query_builder.do()
                    if 'errors' in response:
                        print(f"Retry failed: {response['errors']}")

            candidates = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            print(f"Found {len(candidates)} candidates from Weaviate before rerank.")
            
            if not candidates:
                return []
            
            # 3. Rerank 精排
            scores = []
            rerank_successful = False
            
            if self.config.rerank_api_key and self.config.rerank_base_url:
                try:
                    # DashScope API 请求格式
                    url = self.config.rerank_base_url
                    
                    # DashScope API 需要特定的请求格式
                    # 过滤空文档，避免API报错
                    documents = []
                    valid_indices = []
                    for i, doc in enumerate(candidates):
                        doc_content = doc.get('parent_content', doc.get('content', ''))
                        if doc_content and doc_content.strip():  # 确保文档不为空
                            documents.append(doc_content)
                            valid_indices.append(i)
                    
                    if not documents:
                        print("警告：所有文档内容为空，跳过重排序")
                        rerank_successful = False
                    else:
                        payload = {
                            "input": {
                                "query": query,
                                "documents": documents
                            },
                            "model": self.config.rerank_model_name
                        }
                    
                    headers = {
                        "Authorization": f"Bearer {self.config.rerank_api_key}",
                        "Content-Type": "application/json"
                    }

                    async with httpx.AsyncClient() as client:
                        resp = await client.post(url, json=payload, headers=headers, timeout=10.0)
                        
                        # 记录详细的响应信息用于调试
                        print(f"DashScope重排序API响应状态码: {resp.status_code}")
                        
                        if resp.status_code == 200:
                            try:
                                result = resp.json()
                                print(f"DashScope重排序API响应JSON类型: {type(result)}")
                                
                                # DashScope API 返回格式: {"output": {"results": [{"index": 0, "relevance_score": 0.721...}, ...]}}
                                if "output" in result and "results" in result["output"]:
                                    # 初始化全为0
                                    scores = [0.0] * len(candidates)
                                    for item in result["output"]["results"]:
                                        idx = item.get("index")
                                        score = item.get("relevance_score")
                                        if idx is not None and idx < len(valid_indices):
                                            # 映射回原始索引
                                            original_idx = valid_indices[idx]
                                            if original_idx < len(scores):
                                                scores[original_idx] = score
                                    rerank_successful = True
                                    print(f"DashScope重排序成功，得到 {len(scores)} 个分数")
                                    print(f"分数范围: {min(scores):.3f} - {max(scores):.3f}")
                                else:
                                    print(f"DashScope重排序响应格式不正确: {result.keys()}")
                                    rerank_successful = False
                            except Exception as e:
                                print(f"DashScope重排序响应JSON解析错误: {e}")
                                print(f"响应内容: {resp.text[:200]}")
                                rerank_successful = False
                        else:
                            print(f"DashScope重排序API错误: {resp.status_code}")
                            print(f"错误响应: {resp.text[:200]}")
                            rerank_successful = False
                except Exception as e:
                    print(f"DashScope重排序API请求失败: {e}")
                    rerank_successful = False
                    
            elif self.local_reranker:
                try:
                    pairs = [[query, doc.get('parent_content', doc['content'])] for doc in candidates]
                    scores = self.local_reranker.compute_score(pairs)
                    if isinstance(scores, float):
                        scores = [scores]
                    rerank_successful = True
                    print(f"本地重排序成功，得到 {len(scores)} 个分数")
                except Exception as e:
                    print(f"本地重排序失败: {e}")
                    rerank_successful = False

            # 如果重排序失败或未配置，使用基于排名的动态分数
            if not rerank_successful:
                print("重排序失败或未配置，使用基于排名的动态分数")
                # 基于排名生成动态分数：排名越靠前分数越高
                # 第一名: 0.9, 第二名: 0.8, 第三名: 0.7, 以此类推
                base_score = 0.9
                decay = 0.1
                scores = []
                for i in range(len(candidates)):
                    score = max(0.1, base_score - (i * decay))
                    scores.append(round(score, 2))
                print(f"生成的动态分数: {scores}")

            if not scores:
                print("警告：未生成任何分数，使用默认分数")
                scores = [0.5] * len(candidates)

            results = []
            for doc, score in zip(candidates, scores):
                if score > settings.RERANK_THRESHOLD:
                    results.append(SearchResult(
                        doc_id = doc['_additional']['id'],
                        content = doc.get('parent_content', doc['content']),
                        score = score,
                        metadata = {"year": doc.get("meta_year")},
                    ))

            results.sort(key = lambda x: x.score, reverse = True)
            return results[:settings.FINAL_RESULTS_LIMIT]
        except Exception as e:
            print(f"Vector search failed: {e}")
            return []
