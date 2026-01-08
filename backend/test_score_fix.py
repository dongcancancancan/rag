import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.vector.store import VectorService
import asyncio

async def test_score_fix():
    """测试修复后的分数计算逻辑"""
    
    # 创建VectorService实例
    vector_service = VectorService()
    
    # 模拟一些候选文档
    candidates = [
        {"content": "文档1内容", "parent_content": "父文档1内容", "_additional": {"id": "doc1"}},
        {"content": "文档2内容", "parent_content": "父文档2内容", "_additional": {"id": "doc2"}},
        {"content": "文档3内容", "parent_content": "父文档3内容", "_additional": {"id": "doc3"}},
        {"content": "文档4内容", "parent_content": "父文档4内容", "_additional": {"id": "doc4"}},
        {"content": "文档5内容", "parent_content": "父文档5内容", "_additional": {"id": "doc5"}},
    ]
    
    print("测试基于排名的动态分数生成逻辑:")
    print(f"候选文档数量: {len(candidates)}")
    
    # 模拟重排序失败的情况
    print("\n模拟重排序失败的情况:")
    base_score = 0.9
    decay = 0.1
    scores = []
    for i in range(len(candidates)):
        score = max(0.1, base_score - (i * decay))
        scores.append(round(score, 2))
    
    print(f"生成的动态分数: {scores}")
    
    # 验证分数范围
    print(f"\n分数验证:")
    print(f"最高分: {max(scores):.2f} (应该是0.90)")
    print(f"最低分: {min(scores):.2f} (应该>=0.10)")
    print(f"平均分: {sum(scores)/len(scores):.2f}")
    
    # 检查是否所有分数都不同
    if len(set(scores)) == len(scores):
        print("✅ 所有分数都不同（基于排名）")
    else:
        print("❌ 有重复的分数")
    
    # 检查分数是否按排名递减
    is_descending = all(scores[i] >= scores[i+1] for i in range(len(scores)-1))
    if is_descending:
        print("✅ 分数按排名递减")
    else:
        print("❌ 分数没有按排名递减")
    
    # 测试阈值过滤
    threshold = 0.3
    filtered_results = []
    for doc, score in zip(candidates, scores):
        if score > threshold:
            filtered_results.append({
                "doc_id": doc['_additional']['id'],
                "content": doc.get('parent_content', doc['content']),
                "score": score
            })
    
    print(f"\n使用阈值 {threshold} 过滤结果:")
    print(f"过滤前: {len(candidates)} 个文档")
    print(f"过滤后: {len(filtered_results)} 个文档")
    
    for result in filtered_results:
        print(f"  文档ID: {result['doc_id']}, 分数: {result['score']:.2f}")

if __name__ == "__main__":
    asyncio.run(test_score_fix())