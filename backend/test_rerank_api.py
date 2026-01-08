import httpx
import json
import asyncio

async def test_rerank_api():
    # 测试两个可能的URL
    urls = [
        "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank",
        "https://dashscope.aliyuncs.com/api/v1"
    ]
    
    api_key = "sk-702851ac338d4c3b92e647a62a6e7298"
    
    # 测试数据
    query = "什么是人工智能"
    documents = [
        "人工智能是计算机科学的一个分支，致力于创建能够执行通常需要人类智能的任务的系统。",
        "机器学习是人工智能的一个子领域，它使计算机能够从数据中学习而无需明确编程。",
        "深度学习是机器学习的一个分支，使用神经网络模拟人脑的工作方式。"
    ]
    
    for url in urls:
        print(f"\n测试URL: {url}")
        
        # 尝试不同的端点格式
        endpoints = [
            "/rerank",
            "/text-rerank",
            ""
        ]
        
        for endpoint in endpoints:
            test_url = f"{url.rstrip('/')}{endpoint}" if endpoint else url
            
            # 尝试不同的请求格式
            payload_formats = [
                {
                    "model": "qwen3-rerank",
                    "query": query,
                    "documents": documents,
                    "top_n": len(documents)
                },
                {
                    "input": {
                        "query": query,
                        "documents": documents
                    },
                    "model": "qwen3-rerank"
                }
            ]
            
            for payload in payload_formats:
                print(f"\n  端点: {endpoint or '(无)'}, 请求格式: {list(payload.keys())}")
                
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                }
                
                try:
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        resp = await client.post(test_url, json=payload, headers=headers)
                        
                        print(f"  状态码: {resp.status_code}")
                        print(f"  响应头: {dict(resp.headers)}")
                        
                        if resp.status_code == 200:
                            try:
                                result = resp.json()
                                print(f"  响应JSON: {json.dumps(result, ensure_ascii=False, indent=2)[:200]}...")
                                return test_url, payload
                            except Exception as e:
                                print(f"  JSON解析错误: {e}")
                                print(f"  响应内容: {resp.text[:200]}")
                        else:
                            print(f"  错误响应: {resp.text[:200]}")
                            
                except Exception as e:
                    print(f"  请求失败: {e}")
    
    return None, None

async def main():
    print("开始测试DashScope重排序API...")
    successful_url, successful_payload = await test_rerank_api()
    
    if successful_url:
        print(f"\n✅ 找到可用的API配置:")
        print(f"   URL: {successful_url}")
        print(f"   请求格式: {successful_payload}")
    else:
        print("\n❌ 所有API测试都失败了")

if __name__ == "__main__":
    asyncio.run(main())