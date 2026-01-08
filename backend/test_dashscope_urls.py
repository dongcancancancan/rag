import httpx
import json
import asyncio

async def test_dashscope_urls():
    """测试DashScope可能的重排序API URL"""
    
    api_key = "sk-39c0e93b53744f2584a45bbf5f0977ce"
    
    # 测试数据
    query = "什么是人工智能"
    documents = [
        "人工智能是计算机科学的一个分支。",
        "机器学习是人工智能的一个子领域。"
    ]
    
    # 可能的base URLs
    base_urls = [
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "https://dashscope.aliyuncs.com/api/v1",
        "https://dashscope.aliyuncs.com/api/v1/services/rerank",
        "https://dashscope.aliyuncs.com"
    ]
    
    # 可能的端点
    endpoints = [
        "/rerank",
        "/text-rerank",
        "/v1/rerank",
        "/v1/text-rerank",
        "/services/rerank/text-rerank",
        "/services/rerank/text-rerank/text-rerank",
        "/services/rerank"
    ]
    
    # 可能的请求格式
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
        },
        {
            "model": "qwen3-rerank",
            "input": {
                "query": query,
                "documents": documents
            }
        }
    ]
    
    successful_tests = []
    
    for base_url in base_urls:
        print(f"\n{'='*60}")
        print(f"测试基础URL: {base_url}")
        print('='*60)
        
        for endpoint in endpoints:
            test_url = f"{base_url.rstrip('/')}{endpoint}"
            
            for i, payload in enumerate(payload_formats, 1):
                print(f"\n  URL: {test_url}")
                print(f"  格式 {i}: {list(payload.keys())}")
                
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
                                print(f"  ✅ 成功!")
                                
                                # 分析响应结构
                                response_info = {
                                    "url": test_url,
                                    "payload_format": i,
                                    "status_code": resp.status_code,
                                    "response_keys": list(result.keys()) if isinstance(result, dict) else str(type(result)),
                                    "sample": str(result)[:100]
                                }
                                successful_tests.append(response_info)
                                
                                # 保存成功的配置
                                config = {
                                    "rerank_api_key": api_key,
                                    "rerank_base_url": test_url,
                                    "rerank_model_name": "qwen3-rerank",
                                    "successful_payload": payload
                                }
                                
                                with open("backend/successful_dashscope_config.json", "w", encoding="utf-8") as f:
                                    json.dump(config, f, indent=2, ensure_ascii=False)
                                print(f"  配置已保存到: backend/successful_dashscope_config.json")
                                
                                return test_url, payload, result
                                
                            except Exception as e:
                                print(f"  JSON解析错误: {e}")
                                print(f"  响应内容: {resp.text[:200]}")
                        elif resp.status_code == 401:
                            print(f"  🔐 认证错误 (API密钥可能无效)")
                            print(f"  错误响应: {resp.text[:200]}")
                        elif resp.status_code == 404:
                            print(f"  🔍 端点未找到")
                        elif resp.status_code == 400:
                            print(f"  ⚠️ 请求格式错误")
                            print(f"  错误响应: {resp.text[:200]}")
                        else:
                            print(f"  ❌ 错误: {resp.status_code}")
                            print(f"  响应头: {dict(resp.headers)}")
                            print(f"  错误内容: {resp.text[:200]}")
                            
                except Exception as e:
                    print(f"  请求失败: {e}")
    
    # 如果没有找到成功的配置，尝试搜索DashScope文档中提到的常见端点
    print(f"\n{'='*60}")
    print("尝试搜索DashScope文档中提到的常见端点...")
    print('='*60)
    
    # 根据DashScope文档，重排序API可能使用这些端点
    documented_urls = [
        "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank",
        "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-embedding/text-embedding",  # 可能是embedding端点
        "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding"  # 另一个可能的端点
    ]
    
    for doc_url in documented_urls:
        print(f"\n测试文档化URL: {doc_url}")
        
        # 尝试GET请求查看端点信息
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(doc_url, headers={"Authorization": f"Bearer {api_key}"})
                print(f"  GET状态码: {resp.status_code}")
                if resp.status_code == 200:
                    print(f"  GET响应: {resp.text[:200]}")
        except Exception as e:
            print(f"  GET请求失败: {e}")
    
    if successful_tests:
        print(f"\n{'='*60}")
        print("找到的成功配置:")
        print('='*60)
        for test in successful_tests:
            print(f"URL: {test['url']}")
            print(f"格式: {test['payload_format']}")
            print(f"响应键: {test['response_keys']}")
            print(f"示例: {test['sample']}")
            print("-" * 40)
    else:
        print(f"\n❌ 所有测试都失败了，可能需要:")
        print("1. 检查API密钥是否正确且有重排序服务的权限")
        print("2. 查看DashScope官方文档获取正确的端点")
        print("3. 确认账户是否开通了重排序服务")
    
    return None, None, None

async def main():
    print("开始探索DashScope重排序API的正确URL...")
    print(f"API密钥: sk-39c0e93b53744f2584a45bbf5f0977ce")
    
    successful_url, successful_payload, result = await test_dashscope_urls()
    
    if successful_url:
        print(f"\n✅ 找到可用的DashScope API配置:")
        print(f"   URL: {successful_url}")
        print(f"   请求格式: {successful_payload}")
    else:
        print("\n❌ 未找到可用的DashScope API配置")

if __name__ == "__main__":
    asyncio.run(main())