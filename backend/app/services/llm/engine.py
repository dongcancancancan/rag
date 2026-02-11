from openai import AsyncOpenAI
import os
import json
from app.core.config import settings
from app.core.config_manager import config_manager

class DeepSeekEngine:
    def __init__(self):
        self.update_config()

    def update_config(self):
        """更新配置"""
        self.config = config_manager.get_config()
        self.client = AsyncOpenAI(
            api_key = self.config.llm_api_key or settings.DEEPSEEK_API_KEY,
            base_url = self.config.llm_base_url or settings.DEEPSEEK_BASE_URL,
        )

    async def query_expansion(self, query: str) -> dict:
        """模块 3: 查询预处理与扩展
        
        对用户查询进行扩展和重写，生成多个相关查询用于检索
        
        Args:
            query: 用户原始查询
            
        Returns:
            包含重写查询和过滤条件的字典
        """
        system_prompt = """
        Role: 你是一个专业的查询扩展助手，负责将用户的原始查询扩展为多个相关查询。
        
        Task: 基于用户的原始查询，生成2-3个语义相似但表述不同的查询，并提供可能的过滤条件。
        
        Requirements:
        1. 生成的查询应与原始查询语义相关
        2. 使用不同的句式和词汇表达相同的意思
        3. 考虑可能的同义词和相关概念
        4. 输出必须是JSON格式，包含rewritten_queries和filters两个字段
        5. rewritten_queries是一个包含扩展查询的列表
        6. filters是一个包含可能过滤条件的字典（如果没有则为空）
        
        示例输出:
        {
            "rewritten_queries": ["原始查询", "扩展查询1", "扩展查询2"],
            "filters": {}
        }
        """
        try:
            # 修正 API 调用: completions.create
            response = await self.client.chat.completions.create(
                model = self.config.llm_model_name,
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query}
                ],
                response_format = {"type": "json_object"}
            )
            result = json.loads(response.choices[0].message.content)
            # 确保返回格式正确
            if not isinstance(result, dict) or "rewritten_queries" not in result:
                return {"rewritten_queries": [query], "filters": {}}
            return result
        except Exception as e:
            print(f"DeepSeek expansion failed: {e}")
            # 降级策略
            return {"rewritten_queries": [query], "filters": {}}
        
    async def extract_metadata(self, content: str) -> dict:
        """
        提取文档元数据 (年份, 标签, 摘要)
        """
        system_prompt = """
        Role: 你是一个专业的文档分析助手。
        
        Task: 分析提供的文档内容（通常是文档的前一部分），提取关键元数据。
        
        Requirements:
        1. 提取文档中明确提到的年份（如2023），如果没有则为null。字段名: meta_year (int)
        2. 提取3-5个核心主题标签。字段名: meta_tags (list[str])
        3. 生成一句话的文档摘要（50字以内）。字段名: meta_summary (str)
        4. 输出必须是JSON格式。
        
        示例输出:
        {
            "meta_year": 2023,
            "meta_tags": ["人工智能", "深度学习", "自然语言处理"],
            "meta_summary": "本文介绍了深度学习在自然语言处理领域的最新进展。"
        }
        """
        try:
            # 截取前 2000 个字符进行分析，避免 Token 过多
            input_text = content[:2000]
            
            response = await self.client.chat.completions.create(
                model = self.config.llm_model_name,
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"文档内容: {input_text}"},
                ],
                response_format = {"type": "json_object"}
            )
            result = json.loads(response.choices[0].message.content)
            return result
        except Exception as e:
            print(f"Metadata extraction failed: {e}")
            return {"meta_year": None, "meta_tags": [], "meta_summary": ""}

    async def extract_chunk_metadata(self, chunk_content: str) -> dict:
        """
        提取父分块元数据 (预留接口)
        """
        system_prompt = """
        Role: 你是一个专业的文档分块分析助手。
        
        Task: 分析文档片段，提取特定的元数据。
        
        Requirements:
        1. 提取片段中涉及的关键实体（人名、地名、机构名）。字段名: entities (list[str])
        2. 概括该片段的核心论点。字段名: summary (str)
        3. 输出必须是JSON格式。
        """
        try:
            response = await self.client.chat.completions.create(
                model = self.config.llm_model_name,
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": chunk_content}
                ],
                response_format = {"type": "json_object"}
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            print(f"Chunk metadata extraction failed: {e}")
            return {}

    async def generate_answer(self, query: str, contexts: list, fallback_to_chat: bool = False) -> str:
        """模块 5: 生成 (Citation Enforcement)
        
        Args:
            query: 用户查询
            contexts: SearchResult对象列表，包含检索到的文档信息
            fallback_to_chat: 如果没有上下文，是否允许闲聊模式
            
        Returns:
            生成的回答，包含引用标注
        """
        try:
            # 1. 无上下文处理
            if not contexts:
                if fallback_to_chat:
                    # 闲聊模式
                    system_prompt = """
                    Role: 你是一个专业的知识库助手 (RAG Assistant)。
                    
                    Guidelines:
                    1. 你的名字是"知识库小助手"。
                    2. 当用户问"你是谁"、"你能做什么"时，请回答：
                       "我是您的知识库小助手。我可以帮助您管理和检索文档知识，通过分析上传的文件来回答您的问题。虽然我基于大语言模型，但我专注于为您提供准确的知识库问答服务。"
                    3. 请保持专业、客观、有帮助的态度。
                    """
                    response = await self.client.chat.completions.create(
                        model = self.config.llm_model_name,
                        messages = [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": query}
                        ]
                    )
                    return response.choices[0].message.content
                else:
                    # 严格限制模式：无文档则不回答
                    return "抱歉，知识库中未找到与您问题相关的内容。我只能根据知识库中的信息进行回答。"

            # 2. RAG 问答模式
            # 生成上下文字符串，包含文档ID和内容
            context_str = "\n\n".join(
                [f"[文档ID: {c.doc_id}] 内容: {c.content}" for c in contexts]
            )

            system_prompt = """
            Role: 你是一个专业的知识库助手 (RAG Assistant)。
            
            Task: 基于提供的上下文信息回答用户问题。
            
            Guidelines:
            1. 身份认同：你是"知识库小助手"，专注于基于已知信息回答问题。
            2. 引用规则：必须严格基于上下文回答，并在句末标注 [文档ID]。
            3. 准确性：严禁编造信息。如果上下文信息不足以回答问题，请直接说明"根据提供的上下文，我无法回答这个问题"。
            4. 冲突处理：如果上下文信息存在冲突，请客观指出冲突点。
            5. 回答风格：保持专业、简洁、客观。
            """

            # 修正 API 调用: completions.create
            response = await self.client.chat.completions.create(
                model = self.config.llm_model_name,
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"问题: {query}\n\n上下文: \n{context_str}"}
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"DeepSeek generate failed: {e}")
            # 降级策略
            return "抱歉，生成回答时出现错误，请稍后重试。"
