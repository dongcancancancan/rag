"""
Weaviate数据探索器 - 用于查看和搜索weaviate库中的分块数据
"""
import logging
from typing import List, Dict, Any, Optional
import weaviate
from app.core.config import settings

logger = logging.getLogger(__name__)

class WeaviateExplorer:
    """Weaviate数据探索器"""
    
    def __init__(self):
        self.client = None
        self.class_name = settings.WEAVIATE_CLASS_NAME
        self._connect()
    
    def _connect(self):
        """连接Weaviate"""
        try:
            logger.info(f"连接Weaviate: {settings.WEAVIATE_URL}")
            self.client = weaviate.Client(
                url=settings.WEAVIATE_URL,
                timeout_config=(5, 15)
            )
            if not self.client.is_live():
                logger.warning(f"Weaviate连接异常: {settings.WEAVIATE_URL}")
            else:
                logger.info("Weaviate连接成功")
        except Exception as e:
            logger.error(f"连接Weaviate失败: {e}", exc_info=True)
            self.client = None
    
    def get_all_chunks(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """获取所有分块数据
        
        Args:
            limit: 返回数量限制
            offset: 偏移量
            
        Returns:
            分块数据列表
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return []
        
        try:
            query = (
                self.client.query
                .get(self.class_name, [
                    "content",
                    "parent_content",
                    "source",
                    "parent_id",
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "meta_summary",
                    "_additional {id creationTimeUnix}"
                ])
                .with_limit(limit)
                .with_offset(offset)
                .with_sort([{"path": ["_creationTimeUnix"], "order": "desc"}])
            )
            
            response = query.do()
            chunks = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            # 格式化数据
            formatted_chunks = []
            for chunk in chunks:
                formatted = {
                    "id": chunk.get('_additional', {}).get('id', ''),
                    "content": chunk.get('content', ''),
                    "parent_content": chunk.get('parent_content', ''),
                    "source": chunk.get('source', ''),
                    "parent_id": chunk.get('parent_id', ''),
                    "kb_id": chunk.get('kb_id', 0),
                    "meta_year": chunk.get('meta_year'),
                    "meta_tags": chunk.get('meta_tags', []),
                    "meta_summary": chunk.get('meta_summary', ''),
                    "creation_time": chunk.get('_additional', {}).get('creationTimeUnix', 0),
                    "content_preview": self._get_content_preview(chunk.get('content', ''))
                }
                formatted_chunks.append(formatted)
            
            logger.info(f"获取到 {len(formatted_chunks)} 个分块")
            return formatted_chunks
            
        except Exception as e:
            logger.error(f"获取分块数据失败: {e}", exc_info=True)
            return []
    
    def search_chunks(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """搜索分块数据
        
        Args:
            query: 搜索关键词
            limit: 返回数量限制
            
        Returns:
            搜索结果列表
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return []
        
        try:
            # 获取查询向量
            from app.services.vector.store import VectorService
            vector_service = VectorService()
            query_vec = vector_service._get_embedding(query)
            
            if not query_vec:
                return []
            
            # 执行混合搜索
            search_query = (
                self.client.query
                .get(self.class_name, [
                    "content",
                    "parent_content",
                    "source",
                    "parent_id",
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "meta_summary",
                    "_additional {id score}"
                ])
                .with_hybrid(query=query, vector=query_vec, alpha=0.7)
                .with_limit(limit)
            )
            
            response = search_query.do()
            chunks = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            # 格式化数据
            formatted_chunks = []
            for chunk in chunks:
                formatted = {
                    "id": chunk.get('_additional', {}).get('id', ''),
                    "content": chunk.get('content', ''),
                    "parent_content": chunk.get('parent_content', ''),
                    "source": chunk.get('source', ''),
                    "parent_id": chunk.get('parent_id', ''),
                    "kb_id": chunk.get('kb_id', 0),
                    "meta_year": chunk.get('meta_year'),
                    "meta_tags": chunk.get('meta_tags', []),
                    "meta_summary": chunk.get('meta_summary', ''),
                    "score": chunk.get('_additional', {}).get('score', 0),
                    "content_preview": self._get_content_preview(chunk.get('content', ''))
                }
                formatted_chunks.append(formatted)
            
            # 按分数排序
            formatted_chunks.sort(key=lambda x: x.get('score', 0), reverse=True)
            
            logger.info(f"搜索到 {len(formatted_chunks)} 个相关分块")
            return formatted_chunks
            
        except Exception as e:
            logger.error(f"搜索分块数据失败: {e}", exc_info=True)
            return []
    
    def get_chunk_by_id(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """根据ID获取分块详情
        
        Args:
            chunk_id: 分块ID
            
        Returns:
            分块详情或None
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return None
        
        try:
            query = (
                self.client.query
                .get(self.class_name, [
                    "content",
                    "parent_content",
                    "source",
                    "parent_id",
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "meta_summary",
                    "_additional {id creationTimeUnix}"
                ])
                .with_where({
                    "path": ["_id"],
                    "operator": "Equal",
                    "valueText": chunk_id
                })
                .with_limit(1)
            )
            
            response = query.do()
            chunks = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            if not chunks:
                return None
            
            chunk = chunks[0]
            
            # 获取兄弟分块（同一个parent_id的所有子块）
            siblings = []
            parent_id = chunk.get('parent_id')
            if parent_id:
                try:
                    siblings_query = (
                        self.client.query
                        .get(self.class_name, [
                            "content",
                            "_additional {id}"
                        ])
                        .with_where({
                            "operator": "And",
                            "operands": [
                                {
                                    "path": ["parent_id"],
                                    "operator": "Equal",
                                    "valueText": parent_id
                                },
                                {
                                    "path": ["_id"],
                                    "operator": "NotEqual",
                                    "valueText": chunk_id
                                }
                            ]
                        })
                        .with_limit(20) # 限制显示数量
                    )
                    siblings_resp = siblings_query.do()
                    raw_siblings = siblings_resp.get('data', {}).get('Get', {}).get(self.class_name, [])
                    
                    for s in raw_siblings:
                        siblings.append({
                            "id": s.get('_additional', {}).get('id', ''),
                            "content": s.get('content', '')
                        })
                except Exception as e:
                    logger.warning(f"获取兄弟分块失败: {e}")

            return {
                "id": chunk.get('_additional', {}).get('id', ''),
                "content": chunk.get('content', ''),
                "parent_content": chunk.get('parent_content', ''),
                "source": chunk.get('source', ''),
                "parent_id": chunk.get('parent_id', ''),
                "kb_id": chunk.get('kb_id', 0),
                "meta_year": chunk.get('meta_year'),
                "meta_tags": chunk.get('meta_tags', []),
                "meta_summary": chunk.get('meta_summary', ''),
                "creation_time": chunk.get('_additional', {}).get('creationTimeUnix', 0),
                "siblings": siblings  # 新增字段
            }
            
        except Exception as e:
            logger.error(f"获取分块详情失败: {e}", exc_info=True)
            return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取weaviate统计信息
        
        Returns:
            统计信息字典
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return {}
        
        try:
            # 获取总数量
            count_query = (
                self.client.query
                .aggregate(self.class_name)
                .with_meta_count()
            )
            
            count_response = count_query.do()
            total_count = count_response.get('data', {}).get('Aggregate', {}).get(self.class_name, [{}])[0].get('meta', {}).get('count', 0)
            
            # 获取知识库分布
            try:
                # 移除 where 过滤，直接进行 GroupBy
                # 之前的代码使用了 with_group_by_filter 但遗漏了 with_group_by(["kb_id"])，导致分组失效
                kb_dist_query = (
                    self.client.query
                    .aggregate(self.class_name)
                    .with_group_by(["kb_id"])
                    .with_fields("groupedBy {value} meta {count}")
                )
                kb_response = kb_dist_query.do()
                
                if 'errors' in kb_response:
                    logger.warning(f"统计查询失败: {kb_response['errors']}")
                    
            except Exception as e:
                logger.warning(f"构建统计查询失败: {e}")
                kb_response = {}
            
            kb_groups = kb_response.get('data', {}).get('Aggregate', {}).get(self.class_name, [])
            
            kb_distribution = {}
            for group in kb_groups:
                kb_id_val = group.get('groupedBy', {}).get('value')
                count = group.get('meta', {}).get('count', 0)
                
                # 过滤无效的 kb_id (0, None, "0")
                # 注意: kb_id_val 可能是 str 或 int/float，统一转字符串处理
                if kb_id_val:
                    try:
                        # 尝试转 float 再判断，处理 "1.0" 这种情况
                        if float(kb_id_val) != 0:
                            # 最终存储为字符串 key，如果是 "1.0" 这种形式，最好转 int 字符串 "1"
                            # 简单起见，如果它是整数的 float (1.0), 转为 int (1)
                            f_val = float(kb_id_val)
                            if f_val.is_integer():
                                kb_key = str(int(f_val))
                            else:
                                kb_key = str(f_val)
                            kb_distribution[kb_key] = count
                    except (ValueError, TypeError):
                        # 如果无法转数字，但有值，也保留
                        kb_distribution[str(kb_id_val)] = count
            
            return {
                "total_chunks": total_count,
                "kb_distribution": kb_distribution,
                "class_name": self.class_name,
                "weaviate_url": settings.WEAVIATE_URL,
                "connected": self.client.is_live() if self.client else False
            }
            
        except Exception as e:
            logger.error(f"获取统计信息失败: {e}", exc_info=True)
            return {}
    
    def _get_content_preview(self, content: str, max_length: int = 150) -> str:
        """获取内容预览
        
        Args:
            content: 原始内容
            max_length: 最大长度
            
        Returns:
            预览文本
        """
        if not content:
            return ""
        
        # 清理换行和多余空格
        cleaned = ' '.join(content.split())
        if len(cleaned) <= max_length:
            return cleaned
        
        return cleaned[:max_length] + "..."
    
    def get_chunks_by_kb(self, kb_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        """根据知识库ID获取分块
        
        Args:
            kb_id: 知识库ID
            limit: 返回数量限制
            
        Returns:
            分块数据列表
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return []
        
        try:
            query = (
                self.client.query
                .get(self.class_name, [
                    "content",
                    "parent_content",
                    "source",
                    "parent_id",
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "meta_summary",
                    "_additional {id creationTimeUnix}"
                ])
                .with_where({
                    "path": ["kb_id"],
                    "operator": "Equal",
                    "valueInt": int(kb_id)
                })
                .with_limit(limit)
                .with_sort([{"path": ["_creationTimeUnix"], "order": "desc"}])
            )
            
            response = query.do()
            chunks = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            # 格式化数据
            formatted_chunks = []
            for chunk in chunks:
                formatted = {
                    "id": chunk.get('_additional', {}).get('id', ''),
                    "content": chunk.get('content', ''),
                    "parent_content": chunk.get('parent_content', ''),
                    "source": chunk.get('source', ''),
                    "parent_id": chunk.get('parent_id', ''),
                    "kb_id": chunk.get('kb_id', 0),
                    "meta_year": chunk.get('meta_year'),
                    "meta_tags": chunk.get('meta_tags', []),
                    "meta_summary": chunk.get('meta_summary', ''),
                    "creation_time": chunk.get('_additional', {}).get('creationTimeUnix', 0),
                    "content_preview": self._get_content_preview(chunk.get('content', ''))
                }
                formatted_chunks.append(formatted)
            
            logger.info(f"获取到知识库 {kb_id} 的 {len(formatted_chunks)} 个分块")
            return formatted_chunks
            
        except Exception as e:
            logger.error(f"获取知识库分块失败: {e}", exc_info=True)
            return []
    
    def get_parent_chunks(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """获取所有父分块数据（parent_id为空的分块）
        
        Args:
            limit: 返回数量限制
            offset: 偏移量
            
        Returns:
            父分块数据列表
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return []
        
        try:
            query = (
                self.client.query
                .get(self.class_name, [
                    "content",
                    "parent_content",
                    "source",
                    "parent_id",
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "meta_summary",
                    "_additional {id creationTimeUnix}"
                ])
                .with_where({
                    "operator": "Or",
                    "operands": [
                        {
                            "path": ["parent_id"],
                            "operator": "Equal",
                            "valueText": ""
                        },
                        {
                            "path": ["parent_id"],
                            "operator": "IsNull",
                            "valueBoolean": True
                        }
                    ]
                })
                .with_limit(limit)
                .with_offset(offset)
                .with_sort([{"path": ["_creationTimeUnix"], "order": "desc"}])
            )
            
            response = query.do()
            chunks = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            # 格式化数据
            formatted_chunks = []
            for chunk in chunks:
                formatted = {
                    "id": chunk.get('_additional', {}).get('id', ''),
                    "content": chunk.get('content', ''),
                    "parent_content": chunk.get('parent_content', ''),
                    "source": chunk.get('source', ''),
                    "parent_id": chunk.get('parent_id', ''),
                    "kb_id": chunk.get('kb_id', 0),
                    "meta_year": chunk.get('meta_year'),
                    "meta_tags": chunk.get('meta_tags', []),
                    "meta_summary": chunk.get('meta_summary', ''),
                    "creation_time": chunk.get('_additional', {}).get('creationTimeUnix', 0),
                    "content_preview": self._get_content_preview(chunk.get('content', '')),
                    "is_parent": True,
                    "child_count": 0  # 稍后需要统计子分块数量
                }
                formatted_chunks.append(formatted)
            
            logger.info(f"获取到 {len(formatted_chunks)} 个父分块")
            return formatted_chunks
            
        except Exception as e:
            logger.error(f"获取父分块数据失败: {e}", exc_info=True)
            return []
    
    def get_child_chunks_by_parent_id(self, parent_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """根据父分块ID获取所有子分块
        
        Args:
            parent_id: 父分块ID
            limit: 返回数量限制
            
        Returns:
            子分块数据列表
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return []
        
        try:
            query = (
                self.client.query
                .get(self.class_name, [
                    "content",
                    "parent_content",
                    "source",
                    "parent_id",
                    "kb_id",
                    "meta_year",
                    "meta_tags",
                    "meta_summary",
                    "_additional {id creationTimeUnix}"
                ])
                .with_where({
                    "path": ["parent_id"],
                    "operator": "Equal",
                    "valueText": parent_id
                })
                .with_limit(limit)
                .with_sort([{"path": ["_creationTimeUnix"], "order": "asc"}])
            )
            
            response = query.do()
            chunks = response.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            # 格式化数据
            formatted_chunks = []
            for chunk in chunks:
                formatted = {
                    "id": chunk.get('_additional', {}).get('id', ''),
                    "content": chunk.get('content', ''),
                    "parent_content": chunk.get('parent_content', ''),
                    "source": chunk.get('source', ''),
                    "parent_id": chunk.get('parent_id', ''),
                    "kb_id": chunk.get('kb_id', 0),
                    "meta_year": chunk.get('meta_year'),
                    "meta_tags": chunk.get('meta_tags', []),
                    "meta_summary": chunk.get('meta_summary', ''),
                    "creation_time": chunk.get('_additional', {}).get('creationTimeUnix', 0),
                    "content_preview": self._get_content_preview(chunk.get('content', '')),
                    "is_parent": False
                }
                formatted_chunks.append(formatted)
            
            logger.info(f"获取到父分块 {parent_id} 的 {len(formatted_chunks)} 个子分块")
            return formatted_chunks
            
        except Exception as e:
            logger.error(f"获取子分块数据失败: {e}", exc_info=True)
            return []
    
    def get_parent_child_hierarchy(self, limit: int = 50) -> List[Dict[str, Any]]:
        """获取父子分块层次结构
        
        Args:
            limit: 返回父分块数量限制
            
        Returns:
            父子层次结构列表
        """
        if not self.client:
            logger.warning("Weaviate客户端未初始化")
            return []
        
        try:
            # 获取父分块
            parent_chunks = self.get_parent_chunks(limit=limit)
            
            # 为每个父分块获取子分块
            for parent in parent_chunks:
                parent_id = parent["id"]
                child_chunks = self.get_child_chunks_by_parent_id(parent_id, limit=100)
                parent["children"] = child_chunks
                parent["child_count"] = len(child_chunks)
            
            logger.info(f"构建了 {len(parent_chunks)} 个父分块的层次结构")
            return parent_chunks
            
        except Exception as e:
            logger.error(f"获取父子层次结构失败: {e}", exc_info=True)
            return []


# 创建全局实例
weaviate_explorer = WeaviateExplorer()
