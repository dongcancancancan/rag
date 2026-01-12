from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
import sys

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
from sqlalchemy.orm import Session
from fastapi import Depends, Form
from typing import List, Optional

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
        print(f"Error creating KB: {e}")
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
    
    # 记录到数据库
    db_doc = Document(
        filename=file.filename, 
        kb_id=kb_id, 
        status="processing"
    )
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)
    
    # 保存临时文件
    os.makedirs(settings.TEMP_DIR, exist_ok=True)
    temp_path = f"{settings.TEMP_DIR}/{file.filename}"
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # 添加到后台任务
    background_tasks.add_task(process_document_task, temp_path, file.filename, kb_id, db_doc.id)
    return {"message": "File accepted for processing", "doc_id": db_doc.id}

async def process_document_task(file_path: str, filename: str, kb_id: int, doc_id: int):
    """后台处理逻辑"""
    
    # 获取 DB Session (在后台任务中需要手动创建)
    from app.core.database import SessionLocal
    db = SessionLocal()
    
    try:
        print(f"Start processing {filename} for KB {kb_id}...")
        ext = os.path.splitext(filename)[1].lower()
        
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
            print(f"Failed to parse {filename}")
            # 更新状态为失败
            db_doc = db.query(Document).filter(Document.id == doc_id).first()
            if db_doc:
                db_doc.status = "failed"
                db_doc.error_message = "Empty content after parsing"
                db.commit()
            return

        # 2. 提取文档级元数据
        metadata = await llm_engine.extract_metadata(content)
        print(f"Extracted metadata for {filename}: {metadata}")

        # 3. 切片 (Parent-Child)
        parent_chunks, child_chunks = splitter.split_document(content, source=filename, metadata=metadata, kb_id=kb_id)
        
        if not parent_chunks and not child_chunks:
            print(f"Failed to split {filename} into chunks")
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
            
        print(f"Finished processing {filename}. Ingested {len(parent_chunks) + len(child_chunks)} chunks.")
    except Exception as e:
        print(f"Error processing {filename}: {e}")
        # 更新状态为失败
        db_doc = db.query(Document).filter(Document.id == doc_id).first()
        if db_doc:
            db_doc.status = "failed"
            db_doc.error_message = str(e)
            db.commit()
    finally:
        db.close()
        # 清理临时文件
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception as e:
                print(f"Error removing temporary file {file_path}: {e}")

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: SearchRequest):
    # 1. 简单意图识别 (如果 Query 很短或像打招呼/身份询问，则跳过检索)
    skip_retrieval_keywords = ["你好", "hello", "hi", "在吗", "你是谁", "你能做什么", "你的功能", "介绍一下你自己"]
    if len(req.query) < 5 or any(k in req.query.strip() for k in skip_retrieval_keywords):
        # 直接调用 LLM 闲聊，不带上下文
        answer = await llm_engine.generate_answer(req.query, [])
        return ChatResponse(answer=answer, citations=[])

    # 2. 检索 + Rerank (Local Models)
    try:
        # 传入 kb_id
        results = await vector_service.search(req.query, kb_id=req.kb_id)
    except Exception as e:
        print(f"Search failed: {e}")
        results = []
    
    # 3. LLM 生成 (DeepSeek API)
    # 如果没有检索结果，LLM 会基于自身知识回答
    answer = await llm_engine.generate_answer(req.query, results)
    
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
