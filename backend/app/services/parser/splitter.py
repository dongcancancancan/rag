from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.models.schema import DocumentChunk
import uuid
from typing import Tuple, List

class ParentChildSplitter:
    def __init__(self):
        # 父块：上下文窗口 (800-1000)
        self.parent_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=100
        )
        # 子块：精准检索 (300)
        self.child_splitter = RecursiveCharacterTextSplitter(
            chunk_size=300,
            chunk_overlap=50
        )

    def split_document(self, raw_text: str, source: str, metadata: dict = None, kb_id: int = 0) -> Tuple[List[DocumentChunk], List[DocumentChunk]]:
        """
        分割文档为父分块和子分块
        
        返回:
            Tuple[父分块列表, 子分块列表]
        """
        parent_chunks = []
        child_chunks = []
        
        if metadata is None:
            metadata = {}
            
        # 1. 切分父块
        parent_docs = self.parent_splitter.create_documents([raw_text])
        
        for p_doc in parent_docs:
            p_content = p_doc.page_content
            # 生成确定性 Parent ID (基于内容哈希)
            parent_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, p_content[:50]))
            
            # 创建父分块
            parent_chunk = DocumentChunk(
                chunk_id=parent_id,  # 使用parent_id作为chunk_id
                parent_id="",  # 父分块没有父ID
                content=p_content,
                parent_content="",  # 父分块没有父内容
                source=source,
                meta_year=metadata.get('meta_year'),
                meta_tags=metadata.get('meta_tags', []),
                meta_summary=metadata.get('meta_summary'),
                kb_id=kb_id
            )
            parent_chunks.append(parent_chunk)
            
            # 2. 切分子块
            child_docs = self.child_splitter.create_documents([p_content])
            
            for c_doc in child_docs:
                child_chunk = DocumentChunk(
                    parent_id=parent_id,  # 引用父分块ID
                    content=c_doc.page_content,
                    parent_content=p_content[:200],  # 只存储父内容片段，避免冗余
                    source=source,
                    meta_year=metadata.get('meta_year'),
                    meta_tags=metadata.get('meta_tags', []),
                    meta_summary=metadata.get('meta_summary'),
                    kb_id=kb_id
                )
                child_chunks.append(child_chunk)
                
        return parent_chunks, child_chunks
    
    def split_document_legacy(self, raw_text: str, source: str, metadata: dict = None, kb_id: int = 0) -> List[DocumentChunk]:
        """
        旧版本的分割方法（向后兼容）
        只返回子分块，不返回父分块
        """
        _, child_chunks = self.split_document(raw_text, source, metadata, kb_id)
        return child_chunks
