import pdfplumber
import os
from enum import Enum
from app.services.parser.impl import RealParserService

class PipelineType(Enum):
    A_VISUAL = "miner_u"    # PDF/扫描件
    B_DATA = "pandas"       # Excel/CSV
    C_STRUCT = "docling"    # Word/PPT/HTML


class DocumentRouter:
    def __init__(self):
        # 初始化真实解析器
        self.parser = RealParserService()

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
        if ext in [".xlsx", ".xls", ".csv"]:
            return PipelineType.B_DATA
        elif ext in [".doc", ".docx", ".pptx", ".ppt", ".html", ".txt", ".md"]:
            return PipelineType.C_STRUCT
        elif ext == ".pdf":
            # 无论是否扫描件，目前都推荐使用 MinerU (Pipeline A)
            return PipelineType.A_VISUAL
        else:
            # 默认兜底使用 MinerU (视觉模型通常泛化性更好)
            return PipelineType.A_VISUAL
        

    def _is_scanned_pdf(self, path: str) -> bool:
        """ 使用 pdfplumber 检测文本占比 (保留作为辅助工具，目前路由逻辑已简化) """
        try:
            with pdfplumber.open(path) as pdf:
                if not pdf.pages:
                    return False
                page = pdf.pages[0]
                text = page.extract_text()
                # 如果第一页文本极少，视为扫描件
                if not text or len(text.strip()) < 50:
                    return  True
        except:
            return True
        return False

    async def _run_pipeline_a(self, path: str):
        """执行 Pipeline A: MinerU (PDF/图像)"""
        # 调用 impl.py 中的真实逻辑
        return await self.parser.parse_pdf_mineru(path)

    async def _run_pipeline_b(self, path: str):
        """执行 Pipeline B: Pandas (表格数据)"""
        # 调用 impl.py 中的真实逻辑
        return await self.parser.parse_table(path)

    async def _run_pipeline_c(self, path: str):
        """执行 Pipeline C: Docling (Office文档/文本)"""
        # 调用 impl.py 中的真实逻辑
        return await self.parser.parse_office(path)






        