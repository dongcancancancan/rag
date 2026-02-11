import weaviate
from typing import Dict, List, Optional
from FlagEmbedding import FlagModel, FlagReranker
from app.models.schema import DocumentChunk, SearchResult
from app.core.config import settings
from app.core.config_manager import config_manager
import logging
import asyncio
from openai import AsyncOpenAI
import httpx

logger = logging.getLogger(__name__)

class VectorService:
    def __init__(self):
        # 1. 连接weaviate
        logger.info(f"正在连接Weaviate: {settings.WEAVIATE_URL}")
        try:
            self.client = weaviate.Client(
                url=settings.WEAVIATE_URL,
                timeout_config=(5, 15)  # connection timeout, read timeout
            )
            # 测试连接
            if not self.client.is_live():
                logger.warning(f"Weaviate连接异常: {settings.WEAVIATE_URL}")
            else:
                logger.info("Weaviate连接成功")
        except Exception as e:
            logger.error(f"连接Weaviate失败: {e}", exc_info=True)
            self.client = None # Handle gracefully? Or raise?
            
        self.class_name = settings.WEAVIATE_CLASS_NAME
        self.vector_dim: Optional[int] = None
        self._vector_dim_lock = asyncio.Lock()
        
        # 默认使用 valueInt，初始化 Schema 时会动态修正
        self.kb_id_key = "valueInt"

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
            logger.info("初始化Embedding API客户端")
            self.embedding_client = AsyncOpenAI(
                api_key=self.config.embedding_api_key,
                base_url=self.config.embedding_base_url
            )
        else:
            # Modified to avoid blocking startup on network issues when API is not configured yet
            logger.warning("未配置API密钥，跳过本地模型加载以防止启动阻塞。请在设置中配置API。")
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
            logger.warning("未配置Rerank API密钥，跳过本地模型加载。请在设置中配置API。")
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
        desired_properties = [
            {"name": "content", "dataType": ["text"]},
            {"name": "parent_content", "dataType": ["text"]},
            {"name": "source", "dataType": ["text"]},
            {"name": "meta_year", "dataType": ["int"]},
            {"name": "meta_tags", "dataType": ["text[]"]},
            {"name": "meta_summary", "dataType": ["text"]},
            {"name": "parent_id", "dataType": ["text"]},
            {"name": "kb_id", "dataType": ["int"]},
            {"name": "document_id", "dataType": ["int"]},
            {"name": "file_hash", "dataType": ["text"]}
        ]

        if not self.client.schema.exists(self.class_name):
            schema = {
                "class": self.class_name,
                "vectorizer": "none",
                "properties": desired_properties
            }
            self.client.schema.create_class(schema)
            return

        try:
            existing = self.client.schema.get(self.class_name)
            
            # 检测 kb_id 类型
            properties = existing.get("properties", [])
            for prop in properties:
                if prop.get("name") == "kb_id":
                    data_type = prop.get("dataType", [])
                    if "number" in data_type:
                        logger.info("检测到 Schema 中 kb_id 类型为 number, 将使用 valueNumber 进行过滤")
                        self.kb_id_key = "valueNumber"
                    break

            existing_props = {p.get("name") for p in properties if isinstance(p, dict)}
            for prop in desired_properties:
                if prop["name"] in existing_props:
                    continue
                try:
                    self.client.schema.property.create(self.class_name, prop)
                    logger.info(f"Weaviate schema 已添加字段: {prop['name']}")
                except Exception as e:
                    logger.warning(f"Weaviate schema 添加字段失败: {prop['name']}, 错误: {e}")
        except Exception as e:
            logger.warning(f"读取Weaviate schema失败: {e}")

    async def _get_embedding(self, text: str) -> List[float]:
        if self.embedding_client:
            try:
                response = await self.embedding_client.embeddings.create(
                    model=self.config.embedding_model_name,
                    input=text
                )
                embedding = response.data[0].embedding
                if self.vector_dim is None and embedding:
                    self.vector_dim = len(embedding)
                return embedding
            except Exception as e:
                logger.error(f"API向量化失败: {e}", exc_info=True)
                return []
        if self.local_embedding_model:
            embedding = await asyncio.to_thread(self.local_embedding_model.encode, text)
            if self.vector_dim is None and embedding:
                self.vector_dim = len(embedding)
            return embedding
        return []

    async def _ensure_vector_dim(self) -> int:
        if self.vector_dim is not None:
            return self.vector_dim

        async with self._vector_dim_lock:
            if self.vector_dim is not None:
                return self.vector_dim

            probe = await self._get_embedding("dimension_probe")
            if probe:
                self.vector_dim = len(probe)
                return self.vector_dim

            self.vector_dim = 1024
            logger.warning(f"无法获取向量维度，使用默认维度 {self.vector_dim}")
            return self.vector_dim

    async def _weaviate_do(self, query_builder):
        return await asyncio.to_thread(query_builder.do)

    async def ingest(self, chunks: List[DocumentChunk]):
        """ 批量入库 """
        if not self.client:
            logger.warning("Weaviate客户端未初始化，跳过入库操作")
            return

        prepared: List[tuple[str, dict, list[float]]] = []
        for chunk in chunks:
            vector = await self._get_embedding(chunk.content)
            if not vector:
                logger.warning(f"获取分块向量失败: {chunk.chunk_id}")
                continue

            properties = chunk.model_dump(exclude={'chunk_id'})
            if 'kb_id' in properties:
                properties['kb_id'] = int(properties['kb_id'])
            if 'document_id' in properties:
                properties['document_id'] = int(properties['document_id'])
            prepared.append((chunk.chunk_id, properties, vector))

        def add_objects():
            def check_batch_result(results):
                if results is not None:
                    for result in results:
                        if 'result' in result and 'errors' in result['result']:
                            if 'error' in result['result']['errors']:
                                logger.error(f"添加对象时出错: {result['result']['errors']}")

            self.client.batch.configure(
                batch_size=50,
                callback=check_batch_result,
                num_workers=2
            )

            with self.client.batch as batch:
                for chunk_id, props, vec in prepared:
                    batch.add_data_object(
                        data_object=props,
                        class_name=self.class_name,
                        uuid=chunk_id,
                        vector=vec
                    )

        try:
            await asyncio.to_thread(add_objects)
            logger.info(f"成功入库 {len(prepared)} 个分块")
        except Exception as e:
            logger.error(f"向量入库失败: {e}", exc_info=True)
            raise e
    
    async def ingest_parent_child(self, parent_chunks: List[DocumentChunk], child_chunks: List[DocumentChunk]):
        """
        批量入库父分块和子分块
        父分块不做向量化，只存储内容
        子分块进行向量化处理
        
        参数:
            parent_chunks: 父分块列表
            child_chunks: 子分块列表
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化，跳过入库操作")
            return
        
        logger.info(f"准备入库 {len(parent_chunks)} 个父分块和 {len(child_chunks)} 个子分块")
        
        child_prepared: List[tuple[str, dict, list[float]]] = []
        for chunk in child_chunks:
            vector = await self._get_embedding(chunk.content)
            if not vector:
                logger.warning(f"获取子分块向量失败: {chunk.chunk_id}")
                continue
            properties = chunk.model_dump(exclude={'chunk_id'})
            if 'kb_id' in properties:
                properties['kb_id'] = int(properties['kb_id'])
            if 'document_id' in properties:
                properties['document_id'] = int(properties['document_id'])
            child_prepared.append((chunk.chunk_id, properties, vector))

        vector_dim = await self._ensure_vector_dim()
        parent_vector = [0.0] * vector_dim

        parent_prepared: List[tuple[str, dict, list[float]]] = []
        for chunk in parent_chunks:
            properties = chunk.model_dump(exclude={'chunk_id'})
            if 'kb_id' in properties:
                properties['kb_id'] = int(properties['kb_id'])
            if 'document_id' in properties:
                properties['document_id'] = int(properties['document_id'])
            parent_prepared.append((chunk.chunk_id, properties, parent_vector))

        def add_objects():
            def check_batch_result(results):
                if results is not None:
                    for result in results:
                        if 'result' in result and 'errors' in result['result']:
                            if 'error' in result['result']['errors']:
                                logger.error(f"添加对象时出错: {result['result']['errors']}")

            self.client.batch.configure(
                batch_size=50,
                callback=check_batch_result,
                num_workers=2
            )

            with self.client.batch as batch:
                for chunk_id, props, vec in parent_prepared:
                    batch.add_data_object(
                        data_object=props,
                        class_name=self.class_name,
                        uuid=chunk_id,
                        vector=vec
                    )
                for chunk_id, props, vec in child_prepared:
                    batch.add_data_object(
                        data_object=props,
                        class_name=self.class_name,
                        uuid=chunk_id,
                        vector=vec
                    )

        try:
            await asyncio.to_thread(add_objects)
            logger.info(f"父子分块入库完成，总计 {len(parent_prepared) + len(child_prepared)} 个分块")
        except Exception as e:
            logger.error(f"父子分块入库失败: {e}", exc_info=True)
            raise e
    
    async def get_parent_chunk(self, parent_id: str) -> DocumentChunk:
        """
        根据父分块ID获取父分块
        
        参数:
            parent_id: 父分块ID
            
        返回:
            DocumentChunk 对象或 None
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return None
        
        try:
            obj = await asyncio.to_thread(self.client.data_object.get_by_id, parent_id, class_name=self.class_name)
            if not obj:
                logger.warning(f"未找到父分块: {parent_id}")
                return None

            properties = obj.get("properties") if isinstance(obj, dict) else None
            if not isinstance(properties, dict):
                properties = obj if isinstance(obj, dict) else {}

            return DocumentChunk(
                chunk_id=parent_id,
                parent_id=properties.get('parent_id', ''),
                content=properties.get('content', ''),
                parent_content=properties.get('parent_content', ''),
                source=properties.get('source', ''),
                document_id=properties.get('document_id', 0),
                file_hash=properties.get('file_hash'),
                meta_year=properties.get('meta_year'),
                meta_tags=properties.get('meta_tags', []),
                meta_summary=properties.get('meta_summary'),
                kb_id=properties.get('kb_id', 0)
            )
            
        except Exception as e:
            logger.error(f"获取父分块失败: {e}", exc_info=True)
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
            logger.warning("Weaviate客户端未初始化")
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
                    "document_id",
                    "file_hash",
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
            
            response = await self._weaviate_do(query)
            results = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            chunks = []
            for data in results:
                chunk = DocumentChunk(
                    chunk_id=data['_additional']['id'],
                    parent_id=data.get('parent_id', ''),
                    content=data.get('content', ''),
                    parent_content=data.get('parent_content', ''),
                    source=data.get('source', ''),
                    document_id=data.get('document_id', 0),
                    file_hash=data.get('file_hash'),
                    meta_year=data.get('meta_year'),
                    meta_tags=data.get('meta_tags', []),
                    meta_summary=data.get('meta_summary'),
                    kb_id=data.get('kb_id', 0)
                )
                chunks.append(chunk)
            
            logger.info(f"找到 {len(chunks)} 个子分块 (父ID: {parent_id})")
            return chunks
            
        except Exception as e:
            logger.error(f"获取子分块失败: {e}", exc_info=True)
            return []

    async def search(self, query: str, limit: int = None, kb_id: int = None) -> List[SearchResult]:
        search_limit = limit or settings.SEARCH_LIMIT
        
        # 1. 向量化 Query
        query_vec = await self._get_embedding(query)
        if not query_vec:
            return []

        try:
            # 2. weaviate 召回：混合检索（关键词 + 向量），但只检索“子块”（parent_id 非空）
            operands: List[dict] = [
                {
                    "path": ["parent_id"],
                    "operator": "NotEqual",
                    "valueText": ""
                }
            ]
            
            # 使用检测到的类型构建 kb_id_filter
            if kb_id is not None:
                logger.info(f"使用知识库ID过滤搜索: {kb_id} (key: {self.kb_id_key})")
                val = float(kb_id) if self.kb_id_key == "valueNumber" else int(kb_id)
                operands.append({
                    "path": ["kb_id"],
                    "operator": "Equal",
                    self.kb_id_key: val
                })

            where_filter = {"operator": "And", "operands": operands} if len(operands) > 1 else operands[0]

            query_builder = (
                self.client.query
                .get(self.class_name, [
                    "content",
                    "parent_id",
                    "source",
                    "document_id",
                    "file_hash",
                    "meta_year",
                    "meta_tags",
                    "meta_summary",
                    "_additional {id}"
                ])
                .with_hybrid(query=query, vector=query_vec, alpha=0.7)
                .with_where(where_filter)
                .with_limit(search_limit)
            )

            response = await self._weaviate_do(query_builder)
            
            # 错误处理
            if 'errors' in response:
                error_str = str(response['errors'])
                logger.warning(f"Weaviate查询错误: {response['errors']}")
                
                # 处理 stopwords 或 invalid search term -> 降级为 NearVector
                if (
                    "only stopwords provided" in error_str
                    or "invalid search term" in error_str
                    or "no search terms provided" in error_str
                ):
                    logger.warning("Hybrid 检索失败 (可能因 Stopwords)，降级为纯向量近邻检索")
                    
                    # 降级时，只保留 kb_id 过滤，移除 parent_id 过滤
                    # 避免 parent_id 过滤条件中的空字符串触发 stopwords 检查
                    fallback_operands = []
                    if kb_id is not None:
                        val = float(kb_id) if self.kb_id_key == "valueNumber" else int(kb_id)
                        fallback_operands.append({
                            "path": ["kb_id"],
                            "operator": "Equal",
                            self.kb_id_key: val
                        })
                    
                    fallback_filter = None
                    if fallback_operands:
                        fallback_filter = {"operator": "And", "operands": fallback_operands} if len(fallback_operands) > 1 else fallback_operands[0]
                    
                    logger.info(f"降级检索 Filter: {fallback_filter}")

                    query_builder = (
                        self.client.query
                        .get(self.class_name, [
                            "content",
                            "parent_id",
                            "source",
                            "document_id",
                            "file_hash",
                            "meta_year",
                            "meta_tags",
                            "meta_summary",
                            "_additional {id}"
                        ])
                        .with_near_vector({
                            "vector": query_vec
                        })
                        .with_where(fallback_filter)
                        .with_limit(search_limit)
                    )
                    response = await self._weaviate_do(query_builder)
                    if 'errors' in response:
                        logger.error(f"降级检索依然失败: {response['errors']}")

            raw_candidates = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            candidates = raw_candidates if isinstance(raw_candidates, list) else []
            logger.info(f"从Weaviate找到 {len(candidates)} 个候选文档（重排序前）")
            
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
                        doc_content = doc.get('content', '')
                        if doc_content and doc_content.strip():  # 确保文档不为空
                            documents.append(doc_content)
                            valid_indices.append(i)
                    
                    if not documents:
                        logger.warning("所有文档内容为空，跳过重排序")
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
                        logger.debug(f"DashScope重排序API响应状态码: {resp.status_code}")
                        
                        if resp.status_code == 200:
                            try:
                                result = resp.json()
                                logger.debug(f"DashScope重排序API响应JSON类型: {type(result)}")
                                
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
                                    logger.info(f"DashScope重排序成功，得到 {len(scores)} 个分数")
                                    logger.debug(f"分数范围: {min(scores):.3f} - {max(scores):.3f}")
                                else:
                                    logger.warning(f"DashScope重排序响应格式不正确: {result.keys()}")
                                    rerank_successful = False
                            except Exception as e:
                                logger.error(f"DashScope重排序响应JSON解析错误: {e}")
                                logger.debug(f"响应内容: {resp.text[:200]}")
                                rerank_successful = False
                        else:
                            logger.error(f"DashScope重排序API错误: {resp.status_code}")
                            logger.debug(f"错误响应: {resp.text[:200]}")
                            rerank_successful = False
                except Exception as e:
                    logger.error(f"DashScope重排序API请求失败: {e}", exc_info=True)
                    rerank_successful = False
                    
            elif self.local_reranker:
                try:
                    pairs = [[query, doc.get('content', '')] for doc in candidates]
                    scores = self.local_reranker.compute_score(pairs)
                    if isinstance(scores, float):
                        scores = [scores]
                    rerank_successful = True
                    logger.info(f"本地重排序成功，得到 {len(scores)} 个分数")
                except Exception as e:
                    logger.error(f"本地重排序失败: {e}", exc_info=True)
                    rerank_successful = False

            # 如果重排序失败或未配置，使用基于排名的动态分数
            if not rerank_successful:
                logger.info("重排序失败或未配置，使用基于排名的动态分数")
                # 基于排名生成动态分数：排名越靠前分数越高
                # 第一名: 0.9, 第二名: 0.8, 第三名: 0.7, 以此类推
                base_score = 0.9
                decay = 0.1
                scores = []
                for i in range(len(candidates)):
                    score = max(0.1, base_score - (i * decay))
                    scores.append(round(score, 2))
                logger.debug(f"生成的动态分数: {scores}")

            if not scores:
                logger.warning("未生成任何分数，使用默认分数")
                scores = [0.5] * len(candidates)

            merged_by_parent: Dict[str, SearchResult] = {}
            for doc, score in zip(candidates, scores):
                if score > settings.RERANK_THRESHOLD:
                    parent_id = doc.get('parent_id', '')

                    parent_chunk: Optional[DocumentChunk] = None
                    if parent_id:
                        parent_chunk = await self.get_parent_chunk(parent_id)

                    parent_full_content = parent_chunk.content if parent_chunk and parent_chunk.content else ""
                    if not parent_full_content:
                        parent_full_content = doc.get('content', '')

                    result = SearchResult(
                        doc_id=parent_id or doc.get('_additional', {}).get('id', ''),
                        content=parent_full_content,
                        score=score,
                        metadata={"year": doc.get("meta_year")},
                        parent_id=parent_id if parent_id else None,
                        parent_content=parent_full_content if parent_id else None,
                        child_content=doc.get('content'),
                        source=(parent_chunk.source if parent_chunk and parent_chunk.source else doc.get('source')),
                        meta_summary=doc.get('meta_summary'),
                        meta_tags=doc.get('meta_tags', []),
                        meta_year=doc.get('meta_year')
                    )

                    if parent_id:
                        existing = merged_by_parent.get(parent_id)
                        if not existing or result.score > existing.score:
                            merged_by_parent[parent_id] = result
                    else:
                        merged_by_parent[result.doc_id] = result

            results = list(merged_by_parent.values())
            results.sort(key=lambda x: x.score, reverse=True)
            return results[:settings.FINAL_RESULTS_LIMIT]
        except Exception as e:
            logger.error(f"向量搜索失败: {e}", exc_info=True)
            return []
