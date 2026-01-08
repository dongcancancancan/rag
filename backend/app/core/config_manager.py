import json
import os
from app.models.schema import ModelConfig
from app.core.config import settings

class ConfigManager:
    _instance = None
    _config_path = "model_config.json"
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigManager, cls).__new__(cls)
            cls._instance._load_config()
        return cls._instance
    
    def _load_config(self):
        """加载配置"""
        if os.path.exists(self._config_path):
            try:
                with open(self._config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.config = ModelConfig(**data)
            except Exception as e:
                print(f"Failed to load config file: {e}")
                self._init_default_config()
        else:
            self._init_default_config()
            
    def _init_default_config(self):
        """初始化默认配置"""
        self.config = ModelConfig(
            llm_api_key=settings.DEEPSEEK_API_KEY,
            llm_base_url=settings.DEEPSEEK_BASE_URL,
            llm_model_name="deepseek-chat",
            embedding_api_key="",
            embedding_base_url="",
            embedding_model_name="",
            rerank_api_key="",
            rerank_base_url="",
            rerank_model_name="",
            mineru_api_key=""
        )
        self.save_config(self.config)
        
    def get_config(self) -> ModelConfig:
        """获取当前配置"""
        return self.config
    
    def save_config(self, new_config: ModelConfig):
        """保存配置"""
        self.config = new_config
        try:
            with open(self._config_path, 'w', encoding='utf-8') as f:
                json.dump(new_config.model_dump(), f, indent=4, ensure_ascii=False)
            
            # 同时更新 magic-pdf.json
            if new_config.mineru_api_key:
                try:
                    magic_pdf_config = {}
                    if os.path.exists("magic-pdf.json"):
                        with open("magic-pdf.json", "r") as f:
                            magic_pdf_config = json.load(f)
                    
                    magic_pdf_config["mineru_api_key"] = new_config.mineru_api_key
                    
                    with open("magic-pdf.json", "w") as f:
                        json.dump(magic_pdf_config, f, indent=4)
                except Exception as e:
                    print(f"Failed to update magic-pdf.json: {e}")

        except Exception as e:
            print(f"Failed to save config file: {e}")

# 全局单例
config_manager = ConfigManager()
