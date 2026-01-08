import weaviate
from app.core.config import settings
import json

def view_weaviate_data_directly():
    """直接查看 Weaviate 数据"""
    try:
        # 连接 Weaviate
        client = weaviate.Client(
            url=settings.WEAVIATE_URL,
            timeout_config=(10, 30)
        )
        
        print("=" * 80)
        print("Weaviate 数据库直接查看器")
        print("=" * 80)
        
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
        
        # 获取前20条数据
        print(f"\n前20条数据:")
        print("-" * 80)
        
        query = (
            client.query
            .get(class_name, ["content", "source", "kb_id", "parent_id"])
            .with_limit(20)
        )
        
        results = query.do()
        
        if 'data' in results and 'Get' in results['data']:
            data = results['data']['Get'][class_name]
            for i, item in enumerate(data, 1):
                print(f"\n[{i}]")
                print(f"  来源: {item.get('source', 'N/A')}")
                print(f"  KB ID: {item.get('kb_id', 'N/A')}")
                print(f"  父ID: {item.get('parent_id', 'N/A')[:20]}...")
                content = item.get('content', '')
                preview = content[:100] + "..." if len(content) > 100 else content
                print(f"  内容: {preview}")
                print("-" * 80)
        
        # 创建静态 HTML 文件
        create_static_html(client, class_name, total)
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()

def create_static_html(client, class_name, total_count):
    """创建静态 HTML 文件"""
    try:
        # 获取所有数据（限制100条）
        query = (
            client.query
            .get(class_name, ["content", "source", "kb_id", "parent_id"])
            .with_limit(100)
        )
        
        results = query.do()
        
        if 'data' not in results or 'Get' not in results['data']:
            return
        
        data = results['data']['Get'][class_name]
        
        # 生成 HTML
        html_content = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Weaviate 数据查看器 (静态版)</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 2px solid #4CAF50;
            padding-bottom: 10px;
        }}
        .stats {{
            background: #e8f5e9;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }}
        .data-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        .data-table th, .data-table td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }}
        .data-table th {{
            background-color: #4CAF50;
            color: white;
        }}
        .data-table tr:nth-child(even) {{
            background-color: #f9f9f9;
        }}
        .data-table tr:hover {{
            background-color: #f1f1f1;
        }}
        .content-preview {{
            max-width: 400px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .kb-badge {{
            display: inline-block;
            padding: 3px 8px;
            border-radius: 12px;
            background: #2196F3;
            color: white;
            font-size: 12px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 Weaviate 数据查看器 (静态版)</h1>
        
        <div class="stats">
            <strong>数据库状态:</strong> ✅ 正常 | 
            <strong>总文档数:</strong> {total_count} | 
            <strong>显示:</strong> {len(data)} 条
        </div>
        
        <table class="data-table">
            <thead>
                <tr>
                    <th>序号</th>
                    <th>来源</th>
                    <th>知识库</th>
                    <th>父ID</th>
                    <th>内容预览</th>
                </tr>
            </thead>
            <tbody>
'''
        
        # 添加数据行
        for i, item in enumerate(data, 1):
            source = item.get('source', 'N/A')
            kb_id = item.get('kb_id', 'N/A')
            parent_id = item.get('parent_id', 'N/A')
            content = item.get('content', '')
            preview = content[:150] + "..." if len(content) > 150 else content
            
            html_content += f'''                <tr>
                    <td>{i}</td>
                    <td>{source}</td>
                    <td><span class="kb-badge">KB {kb_id}</span></td>
                    <td><small>{parent_id[:20]}...</small></td>
                    <td class="content-preview" title="{content.replace('"', '"')}">{preview}</td>
                </tr>
'''
        
        import datetime
        current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        html_content += f'''            </tbody>
        </table>
        
        <div style="margin-top: 20px; color: #666; font-size: 14px;">
            <p>📝 说明：此页面为静态HTML文件，不依赖任何API服务。</p>
            <p>🔄 更新数据：运行 <code>python direct_view.py</code> 重新生成此页面</p>
            <p>📅 生成时间： {current_time} </p>
        </div>
    </div>
</body>
</html>'''
        
        # 保存 HTML 文件
        with open('weaviate_static_view.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"\n✅ 已生成静态HTML文件: weaviate_static_view.html")
        print(f"   文件大小: {len(html_content) / 1024:.1f} KB")
        print(f"   包含数据: {len(data)} 条")
        
    except Exception as e:
        print(f"生成HTML文件时出错: {e}")

if __name__ == "__main__":
    view_weaviate_data_directly()
