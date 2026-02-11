#!/usr/bin/env python3
"""
清空Weaviate向量库脚本
用于清空指定类中的所有数据
"""

import weaviate
import logging
import sys
from typing import Optional

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class WeaviateCleaner:
    """Weaviate数据清理器"""
    
    def __init__(self, weaviate_url: str = "http://localhost:10086"):
        """
        初始化Weaviate清理器
        
        Args:
            weaviate_url: Weaviate服务器地址
        """
        self.weaviate_url = weaviate_url
        self.client = None
        self._connect()
    
    def _connect(self):
        """连接Weaviate"""
        try:
            logger.info(f"正在连接Weaviate: {self.weaviate_url}")
            self.client = weaviate.Client(
                url=self.weaviate_url,
                timeout_config=(5, 15)  # connection timeout, read timeout
            )
            
            # 测试连接
            if not self.client.is_live():
                logger.error(f"Weaviate连接异常: {self.weaviate_url}")
                return False
            else:
                logger.info("Weaviate连接成功")
                return True
                
        except Exception as e:
            logger.error(f"连接Weaviate失败: {e}", exc_info=True)
            return False
    
    def get_all_classes(self):
        """获取所有类名"""
        if not self.client:
            logger.error("Weaviate客户端未初始化")
            return []
        
        try:
            schema = self.client.schema.get()
            classes = [cls["class"] for cls in schema.get("classes", [])]
            logger.info(f"找到 {len(classes)} 个类: {classes}")
            return classes
        except Exception as e:
            logger.error(f"获取类列表失败: {e}", exc_info=True)
            return []
    
    def get_class_statistics(self, class_name: str):
        """获取类的统计信息"""
        if not self.client:
            logger.error("Weaviate客户端未初始化")
            return None
        
        try:
            # 获取对象数量
            query = (
                self.client.query
                .aggregate(class_name)
                .with_meta_count()
            )
            
            response = query.do()
            count = response.get('data', {}).get('Aggregate', {}).get(class_name, [{}])[0].get('meta', {}).get('count', 0)
            
            logger.info(f"类 '{class_name}' 中有 {count} 个对象")
            return count
        except Exception as e:
            logger.error(f"获取类统计信息失败: {e}", exc_info=True)
            return None
    
    def clear_class(self, class_name: str, batch_size: int = 100):
        """
        清空指定类中的所有数据
        
        Args:
            class_name: 类名
            batch_size: 批量删除大小
        """
        if not self.client:
            logger.error("Weaviate客户端未初始化")
            return False
        
        try:
            # 先获取对象数量
            count = self.get_class_statistics(class_name)
            if count == 0:
                logger.info(f"类 '{class_name}' 中没有任何数据，无需清理")
                return True
            
            logger.warning(f"即将清空类 '{class_name}' 中的 {count} 个对象")
            
            # 批量删除对象
            deleted_count = 0
            while True:
                # 获取一批对象ID
                query = (
                    self.client.query
                    .get(class_name, ["_additional {id}"])
                    .with_limit(batch_size)
                )
                
                response = query.do()
                objects = response.get('data', {}).get('Get', {}).get(class_name, [])
                
                if not objects:
                    break
                
                # 批量删除
                ids_to_delete = [obj["_additional"]["id"] for obj in objects]
                
                # 使用批量删除API
                result = self.client.batch.delete_objects(
                    class_name=class_name,
                    where={
                        "operator": "Or",
                        "operands": [
                            {
                                "path": ["id"],
                                "operator": "Equal",
                                "valueText": obj_id
                            }
                            for obj_id in ids_to_delete
                        ]
                    }
                )
                
                deleted_count += len(ids_to_delete)
                logger.info(f"已删除 {deleted_count}/{count} 个对象")
                
                # 如果删除的数量小于批量大小，说明已经删完了
                if len(objects) < batch_size:
                    break
            
            logger.info(f"成功清空类 '{class_name}'，共删除 {deleted_count} 个对象")
            return True
            
        except Exception as e:
            logger.error(f"清空类 '{class_name}' 失败: {e}", exc_info=True)
            return False
    
    def clear_all_classes(self, batch_size: int = 100):
        """
        清空所有类中的数据
        
        Args:
            batch_size: 批量删除大小
        """
        if not self.client:
            logger.error("Weaviate客户端未初始化")
            return False
        
        try:
            classes = self.get_all_classes()
            if not classes:
                logger.info("没有找到任何类")
                return True
            
            success = True
            for class_name in classes:
                if not self.clear_class(class_name, batch_size):
                    success = False
                    logger.error(f"清空类 '{class_name}' 失败")
                else:
                    logger.info(f"成功清空类 '{class_name}'")
            
            return success
            
        except Exception as e:
            logger.error(f"清空所有类失败: {e}", exc_info=True)
            return False
    
    def delete_class(self, class_name: str):
        """
        删除整个类（包括schema）
        
        Args:
            class_name: 类名
        """
        if not self.client:
            logger.error("Weaviate客户端未初始化")
            return False
        
        try:
            # 检查类是否存在
            schema = self.client.schema.get()
            classes = [cls["class"] for cls in schema.get("classes", [])]
            
            if class_name not in classes:
                logger.warning(f"类 '{class_name}' 不存在")
                return True
            
            logger.warning(f"即将删除类 '{class_name}'（包括schema）")
            
            # 先清空数据
            self.clear_class(class_name)
            
            # 删除类
            self.client.schema.delete_class(class_name)
            
            logger.info(f"成功删除类 '{class_name}'")
            return True
            
        except Exception as e:
            logger.error(f"删除类 '{class_name}' 失败: {e}", exc_info=True)
            return False

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="清空Weaviate向量库")
    parser.add_argument("--url", default="http://localhost:10086", help="Weaviate服务器地址")
    parser.add_argument("--class", dest="class_name", help="要清空的类名（默认清空所有类）")
    parser.add_argument("--delete-class", action="store_true", help="删除整个类（包括schema）")
    parser.add_argument("--list-classes", action="store_true", help="列出所有类")
    parser.add_argument("--batch-size", type=int, default=100, help="批量删除大小")
    
    args = parser.parse_args()
    
    # 创建清理器
    cleaner = WeaviateCleaner(args.url)
    
    if not cleaner.client:
        logger.error("无法连接到Weaviate，请检查服务器是否运行")
        sys.exit(1)
    
    # 列出所有类
    if args.list_classes:
        classes = cleaner.get_all_classes()
        for class_name in classes:
            count = cleaner.get_class_statistics(class_name)
            print(f"{class_name}: {count} 个对象")
        sys.exit(0)
    
    # 删除整个类
    if args.delete_class and args.class_name:
        if cleaner.delete_class(args.class_name):
            logger.info(f"成功删除类 '{args.class_name}'")
            sys.exit(0)
        else:
            logger.error(f"删除类 '{args.class_name}' 失败")
            sys.exit(1)
    
    # 清空指定类或所有类
    if args.class_name:
        # 清空指定类
        if cleaner.clear_class(args.class_name, args.batch_size):
            logger.info(f"成功清空类 '{args.class_name}'")
            sys.exit(0)
        else:
            logger.error(f"清空类 '{args.class_name}' 失败")
            sys.exit(1)
    else:
        # 清空所有类
        if cleaner.clear_all_classes(args.batch_size):
            logger.info("成功清空所有类")
            sys.exit(0)
        else:
            logger.error("清空所有类失败")
            sys.exit(1)

if __name__ == "__main__":
    main()
