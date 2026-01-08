import os
import shutil
import tempfile
from docling.document_converter import DocumentConverter

# 尝试导入新版 magic-pdf
try:
    from magic_pdf.tools.common import do_parse
    HAS_MAGIC_PDF = True
except ImportError:
    HAS_MAGIC_PDF = False
    print("Warning: magic-pdf not installed or version incompatible. PDF parsing will fail.")

class RealParserService:
    def __init__(self):
        self.docling = DocumentConverter()

    async def parse_pdf_mineru(self, file_path: str) -> str:
        """调用本地 GPU 运行 MinerU (适配 magic-pdf v1.3.12+)"""
        if not HAS_MAGIC_PDF:
            return ""

        try:
            # 从 ConfigManager 获取 API Key (如果需要的话，虽然本地模式通常不需要)
            from app.core.config_manager import config_manager
            config = config_manager.get_config()
            if config.mineru_api_key:
                os.environ['MINERU_API_KEY'] = config.mineru_api_key

            # 创建临时输出目录
            with tempfile.TemporaryDirectory() as temp_dir:
                file_name = os.path.splitext(os.path.basename(file_path))[0]
                
                # 读取 PDF 内容
                with open(file_path, "rb") as f:
                    pdf_bytes = f.read()

                # 调用 magic-pdf 解析
                # 注意：do_parse 会在 output_dir 下创建以 file_name 命名的子目录
                do_parse(
                    output_dir=temp_dir,
                    pdf_file_name=file_name,
                    pdf_bytes_or_dataset=pdf_bytes,
                    model_list=[],  # 让其自动选择模型
                    parse_method='auto',
                    debug_able=False,
                    f_dump_md=True,
                    f_dump_middle_json=False,
                    f_dump_model_json=False,
                    f_dump_orig_pdf=False,
                    f_dump_content_list=False
                )

                # 构建生成的 markdown 文件路径
                # 结构通常是: temp_dir/file_name/auto/file_name.md 
                # 或者取决于 parse_method，可能是 temp_dir/file_name/ocr/file_name.md
                # 我们需要遍历查找 .md 文件
                
                md_content = ""
                found = False
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        if file.endswith(".md"):
                            md_path = os.path.join(root, file)
                            with open(md_path, "r", encoding="utf-8") as f:
                                md_content = f.read()
                            found = True
                            break
                    if found:
                        break
                
                return md_content

        except Exception as e:
            print(f"MinerU Error: {e}")
            import traceback
            traceback.print_exc()
            return ""

    async def parse_docling(self, file_path: str) -> str:
        """调用 Docling 解析 Word/PPT"""
        try:
            res = self.docling.convert(file_path)
            return res.document.export_to_markdown()
        except Exception as e:
            print(f"Docling Error: {e}")
            return ""
