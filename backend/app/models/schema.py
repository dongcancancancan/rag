from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid

class DocumentChunk(BaseModel):
    """存入 weaviate 的数据结构"""
    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    parent_id: str
    content: str                # 子块: 用于向量检索(200-300 token)
    parent_content: str         # 父块: 用于向量检索(800-1000 token)
    document_id: int = 0
    file_hash: Optional[str] = None
    meta_year: Optional[int] = None
    meta_tags: List[str] = []
    meta_summary: Optional[str] = None
    source: str = ""
    kb_id: int = 0  # 关联的知识库ID

class SearchRequest(BaseModel):
    """搜索请求"""
    query: str
    kb_id: Optional[int] = None  # 可选知识库过滤

class SearchResult(BaseModel):
    """搜索结果"""
    doc_id: str
    content: str
    score: float
    metadata: Dict[str, Any]
    parent_id: Optional[str] = None
    parent_content: Optional[str] = None
    child_content: Optional[str] = None
    source: Optional[str] = None
    meta_summary: Optional[str] = None
    meta_tags: Optional[List[str]] = None
    meta_year: Optional[int] = None

class ChatResponse(BaseModel):
    """聊天响应"""
    answer: str
    citations: List[SearchResult]

class ModelConfig(BaseModel):
    """模型配置"""
    # LLM Configuration
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com"
    llm_model_name: str = "deepseek-chat"
    
    # Embedding Configuration
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_model_name: str = ""
    
    # Rerank Configuration
    rerank_api_key: str = ""
    rerank_base_url: str = ""
    rerank_model_name: str = ""

    # MinerU Configuration
    mineru_api_key: str = ""

# API Models for Knowledge Base Management
class KBBase(BaseModel):
    name: str
    description: Optional[str] = None

class KBCreate(KBBase):
    pass

class KBResponse(KBBase):
    id: int
    created_at: Any
    
    class Config:
        from_attributes = True

class DocumentResponse(BaseModel):
    id: int
    filename: str
    status: str
    file_hash: Optional[str] = None
    error_message: Optional[str] = None
    created_at: Any
    
    class Config:
        from_attributes = True
