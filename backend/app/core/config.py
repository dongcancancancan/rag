from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os


class Settings(BaseSettings):
    """应用配置类，从环境变量加载配置"""
    
    # 基础配置
    PROJECT_NAME: str = "RAG Knowledge Base"
    PROJECT_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # DeepSeek API配置
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    
    # Weaviate配置
    WEAVIATE_URL: str = "http://localhost:10086" # Updated to 10086 as requested
    WEAVIATE_CLASS_NAME: str = "EnterpriseKnowledge"
    
    # 模型配置
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-m3"
    RERANK_MODEL_NAME: str = "BAAI/bge-reranker-v2-m3"
    
    # 服务配置
    UVICORN_HOST: str = "0.0.0.0"
    UVICORN_PORT: int = 8000
    
    # 文件处理配置
    TEMP_DIR: str = "temp"
    DATA_DIR: str = "data" # Added DATA_DIR to fix AttributeError
    MAX_FILE_SIZE: int = 100 * 1024 * 1024  # 100MB
    
    # 搜索配置
    SEARCH_LIMIT: int = 50
    RERANK_THRESHOLD: float = 0.3
    FINAL_RESULTS_LIMIT: int = 8
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra='ignore' # Allow extra fields in .env
    )


# Ensure data directory exists
os.makedirs("data", exist_ok=True)
os.makedirs("temp", exist_ok=True)

# 创建全局配置实例
settings = Settings()
