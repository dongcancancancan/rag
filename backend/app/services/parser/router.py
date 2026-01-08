import  pdfplumber
import os
from enum import Enum

class PipelineType(Enum):
    A_VISUAL = "miner_u"    # PDF/扫描件
    B_DATA = "pandas"       # Excel/CSV
    C_STRUCT = "docling"    # Word/PPT/HTML


class DocumentRouter:
    def __init__(self):
        # 初始化本地模型或API客户端
        pass

    async def route_and_parse(self, file_path: str, file_ext: str) -> str:
        """
        核心路由逻辑
        """
        pipeline = self._decide_pipeline(file_path, file_ext)
        print(f"File {file_path} routed to pipeline: {pipeline.value}")

        if pipeline == PipelineType.A_VISUAL:
            return await self._run_pipeline_a(file_path)
        elif pipeline == PipelineType.B_DATA:
            return await self._run_pipeline_b(file_path)
        else:
            return await self._run_pipeline_c(file_path)
        
    
    def _decide_pipeline(self, file_path: str, ext: str) -> PipelineType:
        ext = ext.lower()
        if ext in [".xlsx", ".csv"]:
            return PipelineType.B_DATA
        elif ext in [".doc", ".docx", ".pptx", ".html"]:
            return PipelineType.C_STRUCT
        elif ext == ".pdf":
            if self._is_scanned_pdf(file_path):
                return PipelineType.A_VISUAL
            return PipelineType.A_VISUAL
        else:
            # 默认兜底
            return PipelineType.A_VISUAL
        

def _is_scanned_pdf(self, path: str) -> bool:
    """ 使用 pdfplumber 检测文本占比  """
    try:
        with pdfplumber.open(path) as pdf:
            page = pdf.pages[0]
            text = page.extract_text()
            # 如果第一页文本极少，视为扫描件
            if not text or len(text.strip()) < 50:
                return  True
            
    except:
        return True
    return False

async def _run_pipeline_a(self, path: str):
    # TODO:集成MinerU代码
    # pipe = UNIPine(pdf_bytes, jso_useful_key, image_writer)
    # return pipe.pipe_classify()
    return f"[MOCK] MinerU Parsed Content for {path}"


async def _run_pipeline_b(self, path: str):
    # 逻辑： Pandas 读取 -> DeepSeek 生成描述
    import pandas as pd
    df = pd.read_excel(path)
    # 提取前 10 行做语义摘要(Mock DeepSeek Call)
    summary_prompt = df.head(10).to_markdown()
    # await deeepseek_api.describe_table(summary_prompt)
    return f"[MOCK] Semantic Table Data:{summary_prompt}"


async def _run_pipeline_c(self, path: str):
    # TODO: 继承 Docling
    # converter = DocumentConverter()
    # result = converter.convert(path)
    # return result.document.export_to_markdown()
    return f"[MOCK] Docling Structured Markdown for {path}"





        