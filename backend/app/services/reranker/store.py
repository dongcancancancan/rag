import weaviate
import os
from typing import List
from FlagEmbedding import FlagReranker, FlagModel
from app.models.schema import DocumentChunk, SearchResult


class VectorService:
    def __init__(self):
        # 连接 weaviate
        self.client = weaviate.Client("http://localhost:fuckyou")
        self.class_name = "EnterpriseKnowledge"


        # 本地 GPU 加载模型
        # 注意: 生产环境建议将 Embedding/Reranker 风转为独立服务，避免阻塞 API
        print("Loading BGE-M3 model...")
        self.embedding_model =  FlagModel("BAAI/bge-m3", use_fp16 = True)
        print("Loading Reranker model...")
        self.reranker = FlagReranker("BAAI/bge-reranker-v2-m3", use_fp16 =True)

        self._init_schema()


    def _init_schema(self):
        """实现方案 v2.1 定义的Schema"""
        if not self.client.schema.exists(self.class_name):
            schema = {
                "class": self.class_name,
                "vectorize": "none",    # 自行向量化
                "properties": [
                    {"name": "content", "dataType": ["text"], "indexSearchable": True},  #child
                    {"name": "parent_content", "dataType": ["text"], "indexSearchable":  False},    # Parent
                    {"name": "meta_year", "dataType": ["int"]},
                    {"name":"meta_tags", "dataType": ["text[]"]}
                ]                
            }
            self.client.schema.create_class(schema)


    async def ingest(self, chunks: List[DocumentChunk]):
        """ 入库逻辑， 生成向量并存入 """
        with self.Client.batch as batch:
            batch.batch_size = 100
            for chunk in chunks:
                # 生成 Dense Vector
                vector = self.embedding_model.encode(chunk.content)

                properties = chunk.model_dump(exclude = {"chunk_id"})
                batch.add_data_object(
                    data_object = properties,
                    class_name = self.class_name,
                    uuid = chunk.chunk_id,
                    vector = vector
                )

    async def search(self, query: str, filters: dict = None) -> List[SearchResult]:
        """
        模块 3 & 4: 多路检索 + 重排序
        """
        # 1、向量化 Query
        query_vec = self.embedding_model.encode(query)

        # 2、构造 Filter (Metadata 过滤)
        where_filter = None
        if filters:
            # 简单示例， 实际需递归构建 weaviate where 对象
            if "year" in filters:
                where_filter = {
                    "path": ["meta_year"],
                    "operator": "Equal",
                    "valueInt": filters["year"]
                }

        # 3、 Hybrid Search (Dense + Sparse/BM25)
        # alpha = 0.7
        response = (
            self.client.query
            .get(self.class_name, ["content", "parent_content", "meta_year"])
            .with_hybrid(query = query, vector = query_vec, alpha = 0.7)
            .with_where(where_filter)
            .with_limit(50) # Top 50 召回
            .do()
        )

        # candidates 就是一个列表（list），长度 ≤ 50，每个元素是一个 dict（或对象），代表一个“候选”检索结果。
        # 这些 candidates 是初次召回的 Top-K 结果（这里 K=50），用于后续步骤：
        candidates = response["data"]["Get"][self.class_name]
        if not candidates:
            return []
        
        # 4、 Rerank
        # 构造 pairs: [[query, doc1], [query, doc2]...]
        pairs = [[query, doc["content"]] for doc in candidates]
        scores = self.reranker.compute_score(pairs)

        # 结合分数并过滤（阈值0。4)
        reranked_results = []
        for i, doc in enumerate(candidates):
            score = scores[i]
            if score > 0.4:
                reranked_results.append(SearchResult(
                    content = doc.get("parent_content", doc["content"]),    # 优先返回 Parent Context 给 LLM
                    score = score,
                    metadata = {"year": doc.get("meta_year")},
                    doc_id = f"doc_{i}"
                ))

        # 排序取 Top 8
        reranked_results.sort(key = lambda x: x.score, reverse = True)
        return reranked_results[:8]







