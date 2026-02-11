from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.database import Base

class KnowledgeBase(Base):
    """知识库模型"""
    __tablename__ = "knowledge_bases"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    description = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关联文档
    documents = relationship("Document", back_populates="knowledge_base", cascade="all, delete-orphan")

class Document(Base):
    """文档模型"""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)  # 原始文件名（用于显示）
    safe_filename = Column(String, nullable=True)  # 安全文件名（用于处理）
    file_path = Column(String, nullable=True) # 原始文件存储路径 (可选)
    file_hash = Column(String, index=True, nullable=True) # 用于去重
    status = Column(String, default="pending") # pending, processing, completed, failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    kb_id = Column(Integer, ForeignKey("knowledge_bases.id"))
    knowledge_base = relationship("KnowledgeBase", back_populates="documents")
