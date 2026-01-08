import weaviate
from app.core.config import settings
import json
from collections import defaultdict

def analyze_parent_child_structure():
    """分析父子分块结构"""
    try:
        # 连接 Weaviate
        client = weaviate.Client(
            url=settings.WEAVIATE_URL,
            timeout_config=(10, 30)
        )
        
        print("=" * 100)
        print("父子分块结构分析器")
        print("=" * 100)
        
        # 检查连接
        if not client.is_live():
            print("❌ 无法连接到 Weaviate")
            return
        
        print("✅ 连接成功")
        
        # 获取类名
        class_name = settings.WEAVIATE_CLASS_NAME
        print(f"\n数据库类: {class_name}")
        
        # 获取总文档数
        result = client.query.aggregate(class_name).with_meta_count().do()
        total = result['data']['Aggregate'][class_name][0]['meta']['count']
        print(f"总文档数: {total}")
        
        # 获取所有数据（包含元数据）
        print(f"\n获取所有数据进行分析...")
        query = (
            client.query
            .get(class_name, [
                "content", 
                "parent_content", 
                "source", 
                "parent_id", 
                "kb_id",
                "meta_year",
                "meta_tags",
                "_additional {id}"
            ])
            .with_limit(200)  # 限制200条进行分析
        )
        
        results = query.do()
        
        if 'data' not in results or 'Get' not in results['data']:
            print("❌ 没有获取到数据")
            return
        
        data = results['data']['Get'][class_name]
        print(f"分析数据: {len(data)} 条")
        
        # 分析父子关系
        analyze_relationships(data)
        
        # 分析元数据
        analyze_metadata(data)
        
        # 显示示例数据
        show_examples(data)
        
        # 生成详细报告
        generate_report(data)
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()

def analyze_relationships(data):
    """分析父子关系"""
    print(f"\n{'='*60}")
    print("父子关系分析")
    print(f"{'='*60}")
    
    # 统计有父ID的文档
    has_parent = 0
    no_parent = 0
    parent_ids = set()
    child_ids = set()
    
    for item in data:
        item_id = item.get('_additional', {}).get('id', '')
        parent_id = item.get('parent_id', '')
        
        if parent_id and parent_id.strip():
            has_parent += 1
            parent_ids.add(parent_id)
            child_ids.add(item_id)
        else:
            no_parent += 1
    
    print(f"有父ID的文档: {has_parent} ({has_parent/len(data)*100:.1f}%)")
    print(f"无父ID的文档: {no_parent} ({no_parent/len(data)*100:.1f}%)")
    
    # 查找可能的父文档
    potential_parents = parent_ids - child_ids
    print(f"可能是父文档的ID数量: {len(potential_parents)}")
    
    # 统计每个父ID的子文档数量
    parent_child_count = defaultdict(int)
    for item in data:
        parent_id = item.get('parent_id', '')
        if parent_id:
            parent_child_count[parent_id] += 1
    
    if parent_child_count:
        print(f"\n子文档数量分布:")
        for parent_id, count in sorted(parent_child_count.items(), key=lambda x: x[1], reverse=True)[:10]:
            print(f"  父ID {parent_id[:20]}...: {count} 个子文档")
    
    return has_parent, no_parent

def analyze_metadata(data):
    """分析元数据"""
    print(f"\n{'='*60}")
    print("元数据分析")
    print(f"{'='*60}")
    
    # 统计 meta_year
    years = defaultdict(int)
    years_with_data = 0
    
    # 统计 meta_tags
    tags = defaultdict(int)
    tags_with_data = 0
    
    for item in data:
        # 分析 meta_year
        meta_year = item.get('meta_year')
        if meta_year is not None:
            years[meta_year] += 1
            years_with_data += 1
        
        # 分析 meta_tags
        meta_tags = item.get('meta_tags', [])
        if meta_tags:
            tags_with_data += 1
            for tag in meta_tags:
                tags[tag] += 1
    
    print(f"有 meta_year 的文档: {years_with_data} ({years_with_data/len(data)*100:.1f}%)")
    if years:
        print(f"年份分布:")
        for year, count in sorted(years.items()):
            print(f"  {year}: {count} 个文档")
    
    print(f"\n有 meta_tags 的文档: {tags_with_data} ({tags_with_data/len(data)*100:.1f}%)")
    if tags:
        print(f"标签分布 (前20个):")
        for tag, count in sorted(tags.items(), key=lambda x: x[1], reverse=True)[:20]:
            print(f"  '{tag}': {count} 个文档")
    else:
        print("  注意: 没有找到 meta_tags 数据")

def show_examples(data):
    """显示父子分块示例"""
    print(f"\n{'='*60}")
    print("父子分块示例")
    print(f"{'='*60}")
    
    # 查找有父子关系的示例
    examples = []
    for item in data:
        parent_id = item.get('parent_id', '')
        parent_content = item.get('parent_content', '')
        
        if parent_id and parent_content:
            examples.append(item)
            if len(examples) >= 3:
                break
    
    if not examples:
        print("没有找到完整的父子分块示例")
        return
    
    for i, item in enumerate(examples, 1):
        print(f"\n示例 {i}:")
        print(f"  文档ID: {item.get('_additional', {}).get('id', '')[:30]}...")
        print(f"  来源: {item.get('source', 'N/A')}")
        print(f"  KB ID: {item.get('kb_id', 'N/A')}")
        print(f"  父ID: {item.get('parent_id', 'N/A')[:30]}...")
        
        # 显示元数据
        meta_year = item.get('meta_year')
        meta_tags = item.get('meta_tags', [])
        
        if meta_year is not None:
            print(f"  元数据年份: {meta_year}")
        if meta_tags:
            print(f"  元数据标签: {', '.join(meta_tags[:5])}{'...' if len(meta_tags) > 5 else ''}")
        
        # 显示内容对比
        content = item.get('content', '')
        parent_content = item.get('parent_content', '')
        
        print(f"\n  子分块内容 (前100字符):")
        print(f"    {content[:100]}...")
        
        print(f"\n  父分块内容 (前100字符):")
        print(f"    {parent_content[:100]}...")
        
        # 计算重叠度
        if content and parent_content:
            overlap = calculate_overlap(content, parent_content)
            print(f"  内容重叠度: {overlap:.1f}%")
        
        print(f"{'-'*60}")

def calculate_overlap(text1, text2):
    """计算两个文本的重叠度"""
    words1 = set(text1.lower().split()[:50])  # 取前50个词
    words2 = set(text2.lower().split()[:50])
    
    if not words1 or not words2:
        return 0.0
    
    intersection = words1.intersection(words2)
    union = words1.union(words2)
    
    return len(intersection) / len(union) * 100

def generate_report(data):
    """生成分析报告"""
    print(f"\n{'='*60}")
    print("分析报告总结")
    print(f"{'='*60}")
    
    # 基本统计
    total = len(data)
    has_parent = sum(1 for item in data if item.get('parent_id', ''))
    has_parent_content = sum(1 for item in data if item.get('parent_content', ''))
    has_meta_year = sum(1 for item in data if item.get('meta_year') is not None)
    has_meta_tags = sum(1 for item in data if item.get('meta_tags', []))
    
    print(f"📊 基本统计:")
    print(f"  总文档数: {total}")
    print(f"  有父ID的文档: {has_parent} ({has_parent/total*100:.1f}%)")
    print(f"  有父内容的文档: {has_parent_content} ({has_parent_content/total*100:.1f}%)")
    print(f"  有元数据年份的文档: {has_meta_year} ({has_meta_year/total*100:.1f}%)")
    print(f"  有元数据标签的文档: {has_meta_tags} ({has_meta_tags/total*100:.1f}%)")
    
    # 父子分块实现评估
    print(f"\n🔍 父子分块实现评估:")
    
    if has_parent > 0:
        print(f"  ✅ 父子分块已实现")
        print(f"     - 每个子分块都有 parent_id 字段")
        
        if has_parent_content > 0:
            print(f"  ✅ 父内容存储已实现")
            print(f"     - 子分块存储了父分块的内容片段")
        else:
            print(f"  ⚠️  父内容存储不完整")
            print(f"     - 只有 {has_parent_content} 个子分块有父内容")
    else:
        print(f"  ❌ 父子分块未实现")
        print(f"     - 没有文档包含 parent_id 字段")
    
    # 元数据实现评估
    print(f"\n📋 元数据实现评估:")
    
    if has_meta_year > 0 or has_meta_tags > 0:
        print(f"  ✅ 元数据字段已定义")
        print(f"     - meta_year: {has_meta_year} 个文档有数据")
        print(f"     - meta_tags: {has_meta_tags} 个文档有数据")
        
        if has_meta_year == 0:
            print(f"  ⚠️  meta_year 字段未使用")
        if has_meta_tags == 0:
            print(f"  ⚠️  meta_tags 字段未使用")
    else:
        print(f"  ⚠️  元数据字段定义但未使用")
        print(f"     - meta_year 和 meta_tags 字段存在但为空")
    
    # 建议
    print(f"\n💡 建议:")
    
    if has_parent > 0 and has_parent_content > 0:
        print(f"  1. 父子分块实现良好，可以进一步优化:")
        print(f"     - 确保所有子分块都包含父内容")
        print(f"     - 考虑添加更多元数据字段")
    elif has_parent > 0:
        print(f"  1. 父子分块部分实现，需要改进:")
        print(f"     - 添加父内容存储")
        print(f"     - 确保 parent_id 的有效性")
    else:
        print(f"  1. 需要实现父子分块功能:")
        print(f"     - 添加 parent_id 字段关联")
        print(f"     - 考虑存储父内容片段")
    
    if has_meta_year == 0 and has_meta_tags == 0:
        print(f"  2. 元数据字段需要填充数据:")
        print(f"     - 在文档处理时提取年份信息")
        print(f"     - 添加文档标签分类")
    
    print(f"\n📁 生成详细数据文件: parent_child_analysis.json")
    
    # 保存详细数据
    analysis_data = {
        "summary": {
            "total_documents": total,
            "documents_with_parent_id": has_parent,
            "documents_with_parent_content": has_parent_content,
            "documents_with_meta_year": has_meta_year,
            "documents_with_meta_tags": has_meta_tags,
        },
        "examples": [
            {
                "id": item.get('_additional', {}).get('id', ''),
                "source": item.get('source', ''),
                "kb_id": item.get('kb_id', ''),
                "parent_id": item.get('parent_id', ''),
                "meta_year": item.get('meta_year'),
                "meta_tags": item.get('meta_tags', []),
                "content_preview": item.get('content', '')[:100],
                "parent_content_preview": item.get('parent_content', '')[:100] if item.get('parent_content') else None
            }
            for item in data[:10]  # 保存前10个示例
        ]
    }
    
    with open('parent_child_analysis.json', 'w', encoding='utf-8') as f:
        json.dump(analysis_data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 分析完成！")

if __name__ == "__main__":
    analyze_parent_child_structure()
