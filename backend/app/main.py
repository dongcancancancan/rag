import logging
import os
import re
import shutil
import sys
import uuid
from typing import List, Optional

from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException, Depends, Form
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import uvicorn

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('app.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# 添加当前目录到Python路径，确保可以导入app模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 引入我们刚才补全的模块
from app.models.schema import (
    SearchRequest, ChatResponse, SearchResult, ModelConfig, 
    KBCreate, KBResponse, DocumentResponse
)
from app.services.vector.store import VectorService
from app.services.parser.impl import RealParserService
from app.services.parser.splitter import ParentChildSplitter
from app.services.llm.engine import DeepSeekEngine
from app.core.config import settings
from app.core.config_manager import config_manager
from app.core.database import engine, Base, get_db
from app.models.db_models import KnowledgeBase, Document

# 创建数据库表
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.PROJECT_VERSION,
    debug=settings.DEBUG
)

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def secure_filename(filename: str) -> str:
    """生成安全的文件名，防止路径遍历攻击。
    
    Args:
        filename: 原始文件名
        
    Returns:
        安全的文件名，包含UUID前缀和清理后的名称
    """
    # 移除路径信息，只保留文件名
    filename = os.path.basename(filename)
    
    # 保留中文字符、字母、数字、点、下划线、连字符
    # 只移除可能造成安全问题的字符（如路径分隔符、控制字符等）
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', filename)
    
    # 添加随机UUID前缀防止文件名冲突
    safe_name = f"{uuid.uuid4().hex}_{filename}"
    
    return safe_name


# 全局单例服务
vector_service = VectorService()
parser_service = RealParserService()
splitter = ParentChildSplitter()
llm_engine = DeepSeekEngine()

# --- 知识库 API ---

@app.post("/kb", response_model=KBResponse)
def create_kb(kb: KBCreate, db: Session = Depends(get_db)):
    """创建知识库"""
    try:
        # 检查是否已存在同名知识库
        db_kb = db.query(KnowledgeBase).filter(KnowledgeBase.name == kb.name).first()
        if db_kb:
            raise HTTPException(status_code=400, detail="Knowledge base with this name already exists")
        
        new_kb = KnowledgeBase(name=kb.name, description=kb.description)
        db.add(new_kb)
        db.commit()
        db.refresh(new_kb)
        return new_kb
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建知识库失败: {e}", exc_info=True)
        db.rollback() # 回滚事务
        raise HTTPException(status_code=500, detail=f"Failed to create knowledge base: {str(e)}")

@app.get("/kb", response_model=List[KBResponse])
def list_kbs(db: Session = Depends(get_db)):
    """获取所有知识库"""
    return db.query(KnowledgeBase).all()

@app.get("/kb/{kb_id}/documents", response_model=List[DocumentResponse])
def list_documents(kb_id: int, db: Session = Depends(get_db)):
    """获取知识库下的文档"""
    docs = db.query(Document).filter(Document.kb_id == kb_id).all()
    return docs

@app.delete("/kb/{kb_id}/documents/{doc_id}")
async def delete_document(kb_id: int, doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.kb_id == kb_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        await vector_service.delete_chunks_by_document(document_id=doc_id, kb_id=kb_id)
    except Exception as e:
        logger.error(f"删除文档向量数据失败: {e}", exc_info=True)

    if doc.file_path and os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except Exception as e:
            logger.warning(f"删除文件失败: {doc.file_path}, 错误: {e}")

    db.delete(doc)
    db.commit()
    return {"message": "Document deleted", "doc_id": doc_id}

@app.post("/kb/{kb_id}/documents/{doc_id}/reindex")
async def reindex_document(background_tasks: BackgroundTasks, kb_id: int, doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.kb_id == kb_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not doc.file_path or not os.path.exists(doc.file_path):
        raise HTTPException(status_code=400, detail="Document file not available for reindex")

    try:
        await vector_service.delete_chunks_by_document(document_id=doc_id, kb_id=kb_id)
    except Exception as e:
        logger.error(f"重建前删除旧向量数据失败: {e}", exc_info=True)

    doc.status = "processing"
    doc.error_message = None
    db.commit()

    background_tasks.add_task(process_document_task, doc.file_path, doc.filename, kb_id, doc.id, doc.safe_filename or "")
    return {"message": "Reindex accepted for processing", "doc_id": doc_id}

@app.post("/upload")
async def upload_file(
    background_tasks: BackgroundTasks,
    kb_id: int = Form(...), # 必须指定 kb_id
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """文件上传接口"""
    # 验证 KB 存在
    kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    # 检查文件大小
    if file.size and file.size > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE / (1024 * 1024)}MB"
        )
    
    # 生成安全文件名
    safe_name = secure_filename(file.filename)
    
    # 保存临时文件
    os.makedirs(settings.TEMP_DIR, exist_ok=True)
    temp_path = os.path.join(settings.TEMP_DIR, safe_name)
    
    # 先保存文件以计算哈希值
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # 计算文件哈希值（用于去重）
    import hashlib
    with open(temp_path, "rb") as f:
        file_hash = hashlib.md5(f.read()).hexdigest()
    
    # 检查是否已存在相同文件（基于哈希值和知识库ID）
    existing_doc = db.query(Document).filter(
        Document.file_hash == file_hash,
        Document.kb_id == kb_id
    ).first()
    
    if existing_doc:
        # 如果文件已存在，清理临时文件并返回
        os.remove(temp_path)
        logger.info(f"文件已存在（基于哈希值）: {file.filename}, hash: {file_hash}")
        return {
            "message": f"File '{file.filename}' already exists in this knowledge base (same content)",
            "doc_id": existing_doc.id,
            "status": "duplicate"
        }
    
    # 记录文件哈希值用于调试
    logger.info(f"新文件上传: {file.filename}, hash: {file_hash}, kb_id: {kb_id}")

    kb_data_dir = os.path.join(settings.DATA_DIR, str(kb_id))
    os.makedirs(kb_data_dir, exist_ok=True)
    stored_path = os.path.join(kb_data_dir, safe_name)
    try:
        os.replace(temp_path, stored_path)
    except Exception as e:
        logger.error(f"保存文件到数据目录失败: {e}", exc_info=True)
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(status_code=500, detail="Failed to store uploaded file")
    
    # 记录到数据库
    db_doc = Document(
        filename=file.filename,  # 原始文件名
        safe_filename=safe_name,  # 安全文件名
        file_path=stored_path,
        file_hash=file_hash,  # 文件哈希值
        kb_id=kb_id, 
        status="processing"
    )
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)
    
    background_tasks.add_task(process_document_task, stored_path, file.filename, kb_id, db_doc.id, safe_name)
    return {"message": "File accepted for processing", "doc_id": db_doc.id}

async def process_document_task(file_path: str, original_filename: str, kb_id: int, doc_id: int, safe_filename: str):
    """后台处理逻辑
    
    Args:
        file_path: 临时文件路径
        original_filename: 原始文件名（用于显示）
        kb_id: 知识库ID
        doc_id: 文档ID
        safe_filename: 安全文件名
    """
    
    # 获取 DB Session (在后台任务中需要手动创建)
    from app.core.database import SessionLocal
    db = SessionLocal()
    
    try:
        logger.info(f"开始处理文件: {original_filename} (安全文件名: {safe_filename}), 知识库ID: {kb_id}")
        ext = os.path.splitext(original_filename)[1].lower()

        db_doc = db.query(Document).filter(Document.id == doc_id).first()
        file_hash = db_doc.file_hash if db_doc else None
        
        # 1. 解析 (GPU MinerU 或 CPU Docling)
        content = ""
        if ext == ".pdf":
            content = await parser_service.parse_pdf_mineru(file_path)
        elif ext in [".docx", ".pptx"]:
            content = await parser_service.parse_docling(file_path)
        else:
            # 兜底纯文本读取
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            except UnicodeDecodeError:
                # 尝试使用其他编码
                with open(file_path, 'r', encoding='gbk', errors='ignore') as f:
                    content = f.read()

        if not content:
            logger.warning(f"文件解析失败，内容为空: {original_filename}")
            # 更新状态为失败
            db_doc = db.query(Document).filter(Document.id == doc_id).first()
            if db_doc:
                db_doc.status = "failed"
                db_doc.error_message = "Empty content after parsing"
                db.commit()
            return

        # 2. 提取文档级元数据
        metadata = await llm_engine.extract_metadata(content)
        logger.info(f"提取文档元数据成功: {original_filename}, 元数据: {metadata}")

        # 3. 切片 (Parent-Child)
        parent_chunks, child_chunks = splitter.split_document(
            content,
            source=original_filename,
            metadata=metadata,
            kb_id=kb_id,
            document_id=doc_id,
            file_hash=file_hash
        )
        
        if not parent_chunks and not child_chunks:
            logger.warning(f"文档切片失败，未生成任何分块: {original_filename}")
            # 更新状态为失败
            db_doc = db.query(Document).filter(Document.id == doc_id).first()
            if db_doc:
                db_doc.status = "failed"
                db_doc.error_message = "No chunks generated"
                db.commit()
            return
        
        # 3. 向量化并入库 - 分别存储父块和子块
        await vector_service.ingest_parent_child(parent_chunks, child_chunks)
        
        # 更新状态为成功
        db_doc = db.query(Document).filter(Document.id == doc_id).first()
        if db_doc:
            db_doc.status = "completed"
            db.commit()
            
        logger.info(f"文件处理完成: {original_filename}, 已入库分块数: {len(parent_chunks) + len(child_chunks)}")
    except Exception as e:
        logger.error(f"文件处理过程中发生错误: {original_filename}", exc_info=True)
        # 更新状态为失败
        db_doc = db.query(Document).filter(Document.id == doc_id).first()
        if db_doc:
            db_doc.status = "failed"
            db_doc.error_message = str(e)
            db.commit()
    finally:
        db.close()

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: SearchRequest):
    # 1. 简单意图识别 (如果 Query 很短或像打招呼/身份询问，则跳过检索)
    skip_retrieval_keywords = ["你好", "hello", "hi", "在吗", "你是谁", "你能做什么", "你的功能", "介绍一下你自己"]
    if len(req.query) < 5 or any(k in req.query.strip() for k in skip_retrieval_keywords):
        # 直接调用 LLM 闲聊，不带上下文
        answer = await llm_engine.generate_answer(req.query, [], fallback_to_chat=True)
        return ChatResponse(answer=answer, citations=[])

    # 2. 检索 + Rerank (Local Models)
    try:
        # 传入 kb_id
        results = await vector_service.search(req.query, kb_id=req.kb_id)
    except Exception as e:
        logger.error(f"搜索失败: {e}", exc_info=True)
        results = []
    
    # 3. LLM 生成 (DeepSeek API)
    # 强制限制：如果没有检索结果，禁止基于自身知识回答
    answer = await llm_engine.generate_answer(req.query, results, fallback_to_chat=False)
    
    return ChatResponse(answer=answer, citations=results)

@app.get("/config", response_model=ModelConfig)
async def get_config():
    """获取当前模型配置"""
    return config_manager.get_config()

@app.post("/config", response_model=ModelConfig)
async def update_config(config: ModelConfig):
    """更新模型配置"""
    config_manager.save_config(config)
    # 更新服务配置
    llm_engine.update_config()
    vector_service.update_config()
    return config


# --- Weaviate数据探索API ---
from app.services.weaviate_explorer import weaviate_explorer
from typing import Dict, Any

@app.get("/weaviate/statistics")
async def get_weaviate_statistics():
    """获取Weaviate统计信息"""
    try:
        stats = weaviate_explorer.get_statistics()
        return stats
    except Exception as e:
        logger.error(f"获取Weaviate统计信息失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get weaviate statistics: {str(e)}")

@app.get("/weaviate/chunks")
async def get_weaviate_chunks(
    limit: int = 100,
    offset: int = 0,
    kb_id: Optional[int] = None
):
    """获取Weaviate中的分块数据
    
    Args:
        limit: 返回数量限制
        offset: 偏移量
        kb_id: 知识库ID过滤
    """
    try:
        if kb_id:
            chunks = weaviate_explorer.get_chunks_by_kb(kb_id, limit)
        else:
            chunks = weaviate_explorer.get_all_chunks(limit, offset)
        
        return {
            "chunks": chunks,
            "total": len(chunks),
            "limit": limit,
            "offset": offset,
            "kb_id": kb_id
        }
    except Exception as e:
        logger.error(f"获取Weaviate分块数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get weaviate chunks: {str(e)}")

@app.get("/weaviate/chunks/{chunk_id}")
async def get_weaviate_chunk_detail(chunk_id: str):
    """获取分块详情"""
    try:
        chunk = weaviate_explorer.get_chunk_by_id(chunk_id)
        if not chunk:
            raise HTTPException(status_code=404, detail=f"Chunk not found: {chunk_id}")
        return chunk
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取分块详情失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get chunk detail: {str(e)}")

@app.get("/weaviate/search")
async def search_weaviate_chunks(
    query: str,
    limit: int = 50
):
    """搜索Weaviate中的分块"""
    try:
        if not query or not query.strip():
            raise HTTPException(status_code=400, detail="Search query cannot be empty")
        
        chunks = weaviate_explorer.search_chunks(query.strip(), limit)
        
        return {
            "query": query,
            "chunks": chunks,
            "total": len(chunks),
            "limit": limit
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"搜索Weaviate分块失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to search weaviate chunks: {str(e)}")

@app.get("/weaviate/parent-chunks")
async def get_parent_chunks(
    limit: int = 100,
    offset: int = 0,
    kb_id: Optional[int] = None
):
    """获取所有父分块数据
    
    Args:
        limit: 返回数量限制
        offset: 偏移量
        kb_id: 知识库ID过滤
    """
    try:
        parent_chunks = weaviate_explorer.get_parent_chunks(limit, offset)
        
        # 如果有kb_id过滤，过滤结果
        if kb_id is not None:
            parent_chunks = [chunk for chunk in parent_chunks if chunk.get('kb_id') == kb_id]
        
        return {
            "parent_chunks": parent_chunks,
            "total": len(parent_chunks),
            "limit": limit,
            "offset": offset,
            "kb_id": kb_id
        }
    except Exception as e:
        logger.error(f"获取父分块数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get parent chunks: {str(e)}")

@app.get("/weaviate/parent-chunks/{parent_id}/children")
async def get_child_chunks_by_parent(
    parent_id: str,
    limit: int = 50
):
    """根据父分块ID获取所有子分块
    
    Args:
        parent_id: 父分块ID
        limit: 返回数量限制
    """
    try:
        child_chunks = weaviate_explorer.get_child_chunks_by_parent_id(parent_id, limit)
        
        return {
            "parent_id": parent_id,
            "child_chunks": child_chunks,
            "total": len(child_chunks),
            "limit": limit
        }
    except Exception as e:
        logger.error(f"获取子分块数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get child chunks: {str(e)}")

@app.get("/weaviate/hierarchy")
async def get_parent_child_hierarchy(
    limit: int = 50,
    kb_id: Optional[int] = None
):
    """获取父子分块层次结构
    
    Args:
        limit: 返回父分块数量限制
        kb_id: 知识库ID过滤
    """
    try:
        hierarchy = weaviate_explorer.get_parent_child_hierarchy(limit)
        
        # 如果有kb_id过滤，过滤结果
        if kb_id is not None:
            hierarchy = [parent for parent in hierarchy if parent.get('kb_id') == kb_id]
        
        return {
            "hierarchy": hierarchy,
            "total_parents": len(hierarchy),
            "total_children": sum(len(parent.get('children', [])) for parent in hierarchy),
            "limit": limit,
            "kb_id": kb_id
        }
    except Exception as e:
        logger.error(f"获取父子层次结构失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get parent-child hierarchy: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
