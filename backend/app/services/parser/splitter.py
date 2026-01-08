from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.models.schema import DocumentChunk
import uuid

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

    def split_document(self, raw_text: str, source: str, metadata: dict = None) -> list[DocumentChunk]:
        chunks = []
        if metadata is None:
            metadata = {}
            
        # 1. 切分父块
        parent_docs = self.parent_splitter.create_documents([raw_text])
        
        for p_doc in parent_docs:
            p_content = p_doc.page_content
            # 生成确定性 Parent ID (基于内容哈希)
            parent_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, p_content[:50]))
            
            # 2. 切分子块
            child_docs = self.child_splitter.create_documents([p_content])
            
            for c_doc in child_docs:
                chunks.append(DocumentChunk(
                    parent_id=parent_id,
                    content=c_doc.page_content,
                    parent_content=p_content,
                    source=source,
                    meta_year=metadata.get('meta_year'),
                    meta_tags=metadata.get('meta_tags', []),
                    meta_summary=metadata.get('meta_summary')
                ))
        return chunks
