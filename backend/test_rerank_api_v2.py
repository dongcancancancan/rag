import httpx
import json
import asyncio

async def test_rerank_api():
    # 使用正确的API密钥
    api_key = "sk-39c0e93b53744f2584a45bbf5f0977ce"
    
    # 测试URL - 使用配置文件中的URL
    base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    
    # 测试不同的端点
    endpoints = [
        "/rerank",
        "/text-rerank",
        "/services/rerank/text-rerank/text-rerank"
    ]
    
    # 测试数据
    query = "什么是人工智能"
    documents = [
        "人工智能是计算机科学的一个分支，致力于创建能够执行通常需要人类智能的任务的系统。",
        "机器学习是人工智能的一个子领域，它使计算机能够从数据中学习而无需明确编程。",
        "深度学习是机器学习的一个分支，使用神经网络模拟人脑的工作方式。"
    ]
    
    # 尝试不同的请求格式
    payload_formats = [
        # 格式1: 类似OpenAI的格式
        {
            "model": "qwen3-rerank",
            "query": query,
            "documents": documents,
            "top_n": len(documents)
        },
        # 格式2: DashScope可能使用的格式
        {
            "input": {
                "query": query,
                "documents": documents
            },
            "model": "qwen3-rerank"
        },
        # 格式3: 另一种可能的格式
        {
            "model": "qwen3-rerank",
            "input": {
                "query": query,
                "documents": documents
            },
            "parameters": {
                "top_n": len(documents)
            }
        }
    ]
    
    for endpoint in endpoints:
        test_url = f"{base_url.rstrip('/')}{endpoint}"
        print(f"\n测试端点: {endpoint}")
        print(f"完整URL: {test_url}")
        
        for i, payload in enumerate(payload_formats, 1):
            print(f"\n  尝试格式 {i}: {list(payload.keys())}")
            
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(test_url, json=payload, headers=headers)
                    
                    print(f"  状态码: {resp.status_code}")
                    
                    if resp.status_code == 200:
                        try:
                            result = resp.json()
                            print(f"  ✅ 成功! 响应格式: {type(result)}")
                            print(f"  响应内容预览: {json.dumps(result, ensure_ascii=False)[:200]}...")
                            
                            # 检查响应结构
                            if isinstance(result, dict):
                                if "results" in result:
                                    print(f"  找到 'results' 字段，包含 {len(result['results'])} 个结果")
                                elif "data" in result:
                                    print(f"  找到 'data' 字段")
                                elif "output" in result:
                                    print(f"  找到 'output' 字段")
                            
                            return test_url, payload, result
                        except Exception as e:
                            print(f"  JSON解析错误: {e}")
                            print(f"  响应内容: {resp.text[:200]}")
                    else:
                        print(f"  ❌ 错误: {resp.status_code}")
                        print(f"  响应头: {dict(resp.headers)}")
                        print(f"  错误内容: {resp.text[:200]}")
                        
            except Exception as e:
                print(f"  请求失败: {e}")
    
    return None, None, None

async def main():
    print("开始测试DashScope重排序API（使用正确密钥）...")
    print(f"API密钥: sk-39c0e93b53744f2584a45bbf5f0977ce")
    
    successful_url, successful_payload, result = await test_rerank_api()
    
    if successful_url:
        print(f"\n✅ 找到可用的API配置:")
        print(f"   URL: {successful_url}")
        print(f"   请求格式: {successful_payload}")
        
        # 保存成功的配置到文件
        config = {
            "rerank_api_key": "sk-39c0e93b53744f2584a45bbf5f0977ce",
            "rerank_base_url": successful_url,
            "rerank_model_name": "qwen3-rerank",
            "successful_payload_format": successful_payload
        }
        
        with open("backend/successful_rerank_config.json", "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"   配置已保存到: backend/successful_rerank_config.json")
    else:
        print("\n❌ 所有API测试都失败了")

if __name__ == "__main__":
    asyncio.run(main())