from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
from typing import Optional

app = FastAPI(
    title="RAG System API",
    version="1.0.0",
    debug=True
)

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/upload")
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """简化的文件上传接口"""
    # 检查文件大小 (最大10MB)
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE / (1024 * 1024)}MB"
        )
    
    # 保存临时文件
    temp_dir = "temp"
    os.makedirs(temp_dir, exist_ok=True)
    temp_path = f"{temp_dir}/{file.filename}"
    
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # 添加到后台任务
    background_tasks.add_task(process_document_task_simple, temp_path, file.filename)
    
    return {
        "message": "File accepted for processing",
        "filename": file.filename,
        "size": file.size
    }

async def process_document_task_simple(file_path: str, filename: str):
    """简化的后台处理逻辑"""
    try:
        print(f"Start processing {filename}...")
        
        # 模拟处理延迟
        import asyncio
        await asyncio.sleep(2)
        
        # 获取文件大小
        file_size = os.path.getsize(file_path)
        
        print(f"Finished processing {filename}. File size: {file_size} bytes")
        
    except Exception as e:
        print(f"Error processing {filename}: {e}")
    finally:
        # 清理临时文件
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                print(f"Cleaned up temporary file: {file_path}")
            except Exception as e:
                print(f"Error removing temporary file {file_path}: {e}")

@app.post("/chat")
async def chat_endpoint(query: dict):
    """简化的聊天接口"""
    return {
        "answer": f"这是一个测试响应。您的问题是：{query.get('query', '')}",
        "citations": [
            {
                "doc_id": "test_001",
                "score": 0.95,
                "content": "这是一个测试引用内容。",
                "metadata": {"source": "test_document"}
            }
        ]
    }

@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {"status": "healthy", "service": "RAG API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
