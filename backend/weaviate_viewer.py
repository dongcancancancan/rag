from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import weaviate
from app.core.config import settings
import json

app = Flask(__name__)
CORS(app)  # 启用 CORS 支持

def get_weaviate_client():
    """获取 Weaviate 客户端"""
    return weaviate.Client(
        url=settings.WEAVIATE_URL,
        timeout_config=(10, 30)
    )

@app.route('/')
def index():
    """主页面"""
    return '''
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Weaviate 数据查看器</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                margin: 20px;
                background-color: #f5f5f5;
            }
            .container {
                max-width: 1200px;
                margin: 0 auto;
                background: white;
                padding: 20px;
                border-radius: 8px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            h1 {
                color: #333;
                border-bottom: 2px solid #4CAF50;
                padding-bottom: 10px;
            }
            .stats {
                background: #e8f5e9;
                padding: 15px;
                border-radius: 5px;
                margin-bottom: 20px;
            }
            .data-table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
            }
            .data-table th, .data-table td {
                border: 1px solid #ddd;
                padding: 12px;
                text-align: left;
            }
            .data-table th {
                background-color: #4CAF50;
                color: white;
            }
            .data-table tr:nth-child(even) {
                background-color: #f9f9f9;
            }
            .data-table tr:hover {
                background-color: #f1f1f1;
            }
            .content-preview {
                max-width: 300px;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }
            .controls {
                margin: 20px 0;
                display: flex;
                gap: 10px;
                flex-wrap: wrap;
            }
            button, select, input {
                padding: 8px 12px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 14px;
            }
            button {
                background: #4CAF50;
                color: white;
                cursor: pointer;
            }
            button:hover {
                background: #45a049;
            }
            .modal {
                display: none;
                position: fixed;
                z-index: 1000;
                left: 0;
                top: 0;
                width: 100%;
                height: 100%;
                background-color: rgba(0,0,0,0.5);
            }
            .modal-content {
                background-color: white;
                margin: 5% auto;
                padding: 20px;
                border-radius: 8px;
                width: 80%;
                max-width: 800px;
                max-height: 80%;
                overflow-y: auto;
            }
            .close {
                float: right;
                font-size: 28px;
                font-weight: bold;
                cursor: pointer;
            }
            .kb-badge {
                display: inline-block;
                padding: 3px 8px;
                border-radius: 12px;
                background: #2196F3;
                color: white;
                font-size: 12px;
                margin-right: 5px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>📊 Weaviate 数据查看器</h1>
            
            <div class="stats" id="stats">
                正在加载统计数据...
            </div>
            
            <div class="controls">
                <button onclick="loadData()">刷新数据</button>
                <select id="kbFilter" onchange="loadData()">
                    <option value="">所有知识库</option>
                </select>
                <select id="limitSelect" onchange="loadData()">
                    <option value="10">显示10条</option>
                    <option value="20">显示20条</option>
                    <option value="50">显示50条</option>
                    <option value="100">显示100条</option>
                </select>
                <input type="text" id="searchInput" placeholder="搜索内容..." onkeyup="debouncedSearch()">
            </div>
            
            <div id="loading" style="display: none;">正在加载数据...</div>
            
            <table class="data-table" id="dataTable">
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>来源</th>
                        <th>知识库</th>
                        <th>父ID</th>
                        <th>内容预览</th>
                        <th>操作</th>
                    </tr>
                </thead>
                <tbody id="dataBody">
                    <!-- 数据将通过JavaScript填充 -->
                </tbody>
            </table>
            
            <div id="pagination" style="margin-top: 20px; text-align: center;"></div>
        </div>
        
        <!-- 详情模态框 -->
        <div id="detailModal" class="modal">
            <div class="modal-content">
                <span class="close" onclick="closeModal()">&times;</span>
                <h2>文档详情</h2>
                <div id="modalContent"></div>
            </div>
        </div>
        
        <script>
            let currentPage = 1;
            let totalItems = 0;
            let itemsPerPage = 10;
            let searchTimeout;
            
            // 防抖搜索
            function debouncedSearch() {
                clearTimeout(searchTimeout);
                searchTimeout = setTimeout(() => {
                    currentPage = 1;
                    loadData();
                }, 500);
            }
            
            // 加载数据
            async function loadData() {
                document.getElementById('loading').style.display = 'block';
                document.getElementById('dataBody').innerHTML = '';
                
                const kbFilter = document.getElementById('kbFilter').value;
                const limit = document.getElementById('limitSelect').value;
                const search = document.getElementById('searchInput').value;
                
                try {
                    // 加载统计数据
                    const statsResponse = await fetch('/api/stats');
                    const stats = await statsResponse.json();
                    updateStats(stats);
                    
                    // 加载数据
                    const offset = (currentPage - 1) * itemsPerPage;
                    const response = await fetch(`/api/data?limit=${limit}&offset=${offset}&kb_id=${kbFilter}&search=${encodeURIComponent(search)}`);
                    const data = await response.json();
                    
                    renderData(data.data);
                    updatePagination(data.total);
                    
                    // 更新知识库筛选器
                    updateKBFilters(stats.kb_stats);
                    
                } catch (error) {
                    console.error('加载数据失败:', error);
                    document.getElementById('dataBody').innerHTML = '<tr><td colspan="6">加载数据失败</td></tr>';
                } finally {
                    document.getElementById('loading').style.display = 'none';
                }
            }
            
            // 更新统计数据
            function updateStats(stats) {
                document.getElementById('stats').innerHTML = `
                    <strong>数据库状态:</strong> ✅ 正常 | 
                    <strong>总文档数:</strong> ${stats.total_count} | 
                    <strong>知识库数量:</strong> ${stats.kb_count} |
                    <strong>类名:</strong> ${stats.class_name}
                `;
            }
            
            // 更新知识库筛选器
            function updateKBFilters(kbStats) {
                const select = document.getElementById('kbFilter');
                const currentValue = select.value;
                
                // 清空选项（保留"所有知识库"）
                select.innerHTML = '<option value="">所有知识库</option>';
                
                // 添加知识库选项
                kbStats.forEach(kb => {
                    const option = document.createElement('option');
                    option.value = kb.kb_id;
                    option.textContent = `KB ${kb.kb_id} (${kb.count} 文档)`;
                    select.appendChild(option);
                });
                
                // 恢复之前的选择
                select.value = currentValue;
            }
            
            // 渲染数据表格
            function renderData(data) {
                const tbody = document.getElementById('dataBody');
                tbody.innerHTML = '';
                
                if (data.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="6">没有找到数据</td></tr>';
                    return;
                }
                
                data.forEach((item, index) => {
                    const row = document.createElement('tr');
                    const contentPreview = item.content.length > 100 ? 
                        item.content.substring(0, 100) + '...' : item.content;
                    
                    row.innerHTML = `
                        <td>${item.id || 'N/A'}</td>
                        <td>${item.source || 'N/A'}</td>
                        <td><span class="kb-badge">KB ${item.kb_id}</span></td>
                        <td><small>${item.parent_id ? item.parent_id.substring(0, 8) + '...' : 'N/A'}</small></td>
                        <td class="content-preview" title="${item.content}">${contentPreview}</td>
                        <td><button onclick="showDetail(${index})">查看详情</button></td>
                    `;
                    
                    // 存储完整数据
                    row.dataset.fullData = JSON.stringify(item);
                    tbody.appendChild(row);
                });
            }
            
            // 显示详情
            function showDetail(index) {
                const rows = document.getElementById('dataBody').getElementsByTagName('tr');
                const row = rows[index];
                const data = JSON.parse(row.dataset.fullData);
                
                document.getElementById('modalContent').innerHTML = `
                    <h3>文档详情</h3>
                    <p><strong>ID:</strong> ${data.id || 'N/A'}</p>
                    <p><strong>来源:</strong> ${data.source || 'N/A'}</p>
                    <p><strong>知识库 ID:</strong> ${data.kb_id || 'N/A'}</p>
                    <p><strong>父ID:</strong> ${data.parent_id || 'N/A'}</p>
                    <p><strong>完整内容:</strong></p>
                    <div style="background: #f9f9f9; padding: 15px; border-radius: 5px; max-height: 300px; overflow-y: auto;">
                        ${data.content.replace(/\n/g, '<br>')}
                    </div>
                    ${data.parent_content ? `
                        <p><strong>父内容:</strong></p>
                        <div style="background: #f0f0f0; padding: 15px; border-radius: 5px; max-height: 200px; overflow-y: auto;">
                            ${data.parent_content.substring(0, 500)}${data.parent_content.length > 500 ? '...' : ''}
                        </div>
                    ` : ''}
                `;
                
                document.getElementById('detailModal').style.display = 'block';
            }
            
            // 关闭模态框
            function closeModal() {
                document.getElementById('detailModal').style.display = 'none';
            }
            
            // 更新分页
            function updatePagination(total) {
                totalItems = total;
                const totalPages = Math.ceil(totalItems / itemsPerPage);
                const pagination = document.getElementById('pagination');
                
                if (totalPages <= 1) {
                    pagination.innerHTML = '';
                    return;
                }
                
                let html = '';
                if (currentPage > 1) {
                    html += `<button onclick="changePage(${currentPage - 1})">上一页</button> `;
                }
                
                for (let i = 1; i <= totalPages; i++) {
                    if (i === currentPage) {
                        html += `<button style="background: #45a049;">${i}</button> `;
                    } else {
                        html += `<button onclick="changePage(${i})">${i}</button> `;
                    }
                }
                
                if (currentPage < totalPages) {
                    html += `<button onclick="changePage(${currentPage + 1})">下一页</button>`;
                }
                
                html += `<span style="margin-left: 20px;">共 ${totalItems} 条数据，第 ${currentPage} 页 / 共 ${totalPages} 页</span>`;
                pagination.innerHTML = html;
            }
            
            // 切换页面
            function changePage(page) {
                currentPage = page;
                loadData();
            }
            
            // 页面加载完成后初始化
            document.addEventListener('DOMContentLoaded', function() {
                loadData();
                
                // 点击模态框外部关闭
                window.onclick = function(event) {
                    const modal = document.getElementById('detailModal');
                    if (event.target === modal) {
                        closeModal();
                    }
                };
            });
        </script>
    </body>
    </html>
    '''

@app.route('/api/stats')
def get_stats():
    """获取统计数据"""
    try:
        client = get_weaviate_client()
        class_name = settings.WEAVIATE_CLASS_NAME
        
        # 获取总文档数
        result = client.query.aggregate(class_name).with_meta_count().do()
        total_count = result['data']['Aggregate'][class_name][0]['meta']['count']
        
        # 获取知识库统计
        kb_stats = []
        try:
            # 尝试获取不同的 kb_id
            for kb_id in [1, 2, 3, 4]:
                query = (
                    client.query
                    .aggregate(class_name)
                    .with_where({
                        "path": ["kb_id"],
                        "operator": "Equal",
                        "valueNumber": float(kb_id)
                    })
                    .with_meta_count()
                )
                result = query.do()
                if 'data' in result and 'Aggregate' in result['data']:
                    count = result['data']['Aggregate'][class_name][0]['meta']['count']
                    if count > 0:
                        kb_stats.append({"kb_id": kb_id, "count": count})
        except Exception as e:
            print(f"获取知识库统计时出错: {e}")
        
        response = jsonify({
            "status": "connected",
            "total_count": total_count,
            "kb_count": len(kb_stats),
            "kb_stats": kb_stats,
            "class_name": class_name
        })
        
        # 添加 CORS 头
        response.headers.add('Access-Control-Allow-Origin', '*')
        return response
    except Exception as e:
        print(f"获取统计数据时出错: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/data')
def get_data():
    """获取数据"""
    try:
        client = get_weaviate_client()
        class_name = settings.WEAVIATE_CLASS_NAME
        
        # 获取参数
        limit = int(request.args.get('limit', 10))
        offset = int(request.args.get('offset', 0))
        kb_id = request.args.get('kb_id')
        search = request.args.get('search', '')
        
        print(f"API 请求参数: limit={limit}, offset={offset}, kb_id={kb_id}, search={search}")
        
        # 构建查询
        query_builder = (
            client.query
            .get(class_name, ["content", "parent_content", "source", "parent_id", "kb_id", "_additional {id}"])
            .with_limit(limit)
            .with_offset(offset)
        )
        
        # 添加知识库过滤
        if kb_id and kb_id != '':
            query_builder = query_builder.with_where({
                "path": ["kb_id"],
                "operator": "Equal",
                "valueNumber": float(kb_id)
            })
        
        # 添加搜索过滤
        if search and search != '':
            query_builder = query_builder.with_where({
                "operator": "Like",
                "operands": [
                    {"path": ["content"]},
                    {"value": f"*{search}*"}
                ]
            })
        
        # 执行查询
        results = query_builder.do()
        
        # 获取总数（用于分页）
        count_query = client.query.aggregate(class_name).with_meta_count()
        if kb_id and kb_id != '':
            count_query = count_query.with_where({
                "path": ["kb_id"],
                "operator": "Equal",
                "valueNumber": float(kb_id)
            })
        if search and search != '':
            count_query = count_query.with_where({
                "operator": "Like",
                "operands": [
                    {"path": ["content"]},
                    {"value": f"*{search}*"}
                ]
            })
        
        count_result = count_query.do()
        total = count_result['data']['Aggregate'][class_name][0]['meta']['count']
        
        # 处理结果
        data = []
        if 'data' in results and 'Get' in results['data']:
            items = results['data']['Get'][class_name]
            for item in items:
                data.append({
                    "id": item.get('_additional', {}).get('id', ''),
                    "content": item.get('content', ''),
                    "parent_content": item.get('parent_content', ''),
                    "source": item.get('source', ''),
                    "parent_id": item.get('parent_id', ''),
                    "kb_id": item.get('kb_id', '')
                })
        
        print(f"返回数据: {len(data)} 条，总计: {total}")
        
        response = jsonify({
            "data": data,
            "total": total,
            "limit": limit,
            "offset": offset
        })
        
        # 添加 CORS 头
        response.headers.add('Access-Control-Allow-Origin', '*')
        return response
    except Exception as e:
        print(f"获取数据时出错: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("启动 Weaviate 数据查看器...")
    print(f"访问地址: http://localhost:5000")
    print("按 Ctrl+C 停止服务")
    app.run(host='0.0.0.0', port=5000, debug=False)
