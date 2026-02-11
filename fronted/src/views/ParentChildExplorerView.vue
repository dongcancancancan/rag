<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'

interface ParentChunk {
  id: string
  content: string
  content_preview: string
  parent_content: string
  source: string
  parent_id: string
  kb_id: number
  meta_year?: number
  meta_tags: string[]
  meta_summary: string
  creation_time: number
  is_parent: boolean
  child_count: number
  children?: ChildChunk[]
}

interface ChildChunk {
  id: string
  content: string
  content_preview: string
  parent_content: string
  source: string
  parent_id: string
  kb_id: number
  meta_year?: number
  meta_tags: string[]
  meta_summary: string
  creation_time: number
  is_parent: boolean
}

const parentChunks = ref<ParentChunk[]>([])
const loading = ref(false)
const selectedKbId = ref<string>('all')
const expandedParents = ref<Set<string>>(new Set())

// 获取父子分块层次结构
const fetchParentChildHierarchy = async () => {
  loading.value = true
  try {
    let url = 'http://localhost:8000/weaviate/hierarchy?limit=100'
    if (selectedKbId.value !== 'all') {
      url += `&kb_id=${selectedKbId.value}`
    }
    
    const response = await fetch(url)
    if (!response.ok) throw new Error('获取父子分块层次结构失败')
    
    const data = await response.json()
    parentChunks.value = data.hierarchy
  } catch (error) {
    console.error('获取父子分块层次结构失败:', error)
    parentChunks.value = []
  } finally {
    loading.value = false
  }
}

// 获取子分块
const fetchChildChunks = async (parentId: string) => {
  try {
    const response = await fetch(`http://localhost:8000/weaviate/parent-chunks/${parentId}/children?limit=100`)
    if (!response.ok) throw new Error('获取子分块失败')
    
    const data = await response.json()
    
    // 更新父分块的子分块
    const parentIndex = parentChunks.value.findIndex(p => p.id === parentId)
    if (parentIndex !== -1) {
      const parent = parentChunks.value[parentIndex]
      if (parent) {
        parent.children = data.child_chunks
        parent.child_count = data.total
      }
    }
  } catch (error) {
    console.error('获取子分块失败:', error)
  }
}

// 切换父分块展开状态
const toggleParentExpansion = async (parentId: string) => {
  if (expandedParents.value.has(parentId)) {
    expandedParents.value.delete(parentId)
  } else {
    expandedParents.value.add(parentId)
    // 如果还没有加载子分块，则加载
    const parent = parentChunks.value.find(p => p.id === parentId)
    if (parent && (!parent.children || parent.children.length === 0)) {
      await fetchChildChunks(parentId)
    }
  }
}

// 格式化时间戳
const formatTime = (timestamp: number) => {
  if (!timestamp) return '未知'
  return new Date(timestamp * 1000).toLocaleString('zh-CN')
}

// 初始化
onMounted(() => {
  fetchParentChildHierarchy()
})
</script>

<template>
  <main class="min-h-screen bg-gray-50 p-4 md:p-6">
    <div class="max-w-7xl mx-auto">
      <div class="mb-8">
        <h1 class="text-3xl font-bold text-gray-800 mb-2">父子分块层次浏览器</h1>
        <p class="text-gray-600">按父子关系查看和分析存储在 Weaviate 中的向量分块</p>
      </div>

      <!-- 过滤 -->
      <div class="bg-white rounded-lg p-4 shadow mb-6">
        <div class="flex flex-col md:flex-row gap-4">
          <div class="w-full md:w-64">
            <select
              v-model="selectedKbId"
              @change="fetchParentChildHierarchy"
              class="w-full px-4 py-2 border border-gray-300 rounded focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none bg-white"
            >
              <option value="all">全部知识库</option>
              <option value="1">知识库 1</option>
              <option value="2">知识库 2</option>
            </select>
          </div>
          
          <button
            @click="fetchParentChildHierarchy"
            class="px-6 py-2 bg-blue-600 text-white font-medium rounded hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 transition-all"
          >
            刷新
          </button>
        </div>
      </div>

      <!-- 加载状态 -->
      <div v-if="loading" class="flex justify-center items-center py-12">
        <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>

      <!-- 父子分块层次结构 -->
      <div v-else class="bg-white rounded-lg shadow overflow-hidden">
        <!-- 空状态 -->
        <div v-if="parentChunks.length === 0" class="text-center py-12">
          <svg class="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
          </svg>
          <h3 class="mt-2 text-sm font-medium text-gray-900">暂无数据</h3>
          <p class="mt-1 text-sm text-gray-500">没有找到父分块数据</p>
        </div>

        <!-- 父分块列表 -->
        <div v-else class="divide-y divide-gray-200">
          <div v-for="parent in parentChunks" :key="parent.id" class="hover:bg-gray-50">
            <!-- 父分块 -->
            <div class="p-4">
              <div class="flex items-center gap-3 mb-2">
                <button
                  @click="toggleParentExpansion(parent.id)"
                  class="p-1 hover:bg-gray-200 rounded"
                >
                  <svg 
                    class="w-5 h-5 text-gray-500 transition-transform" 
                    :class="{ 'transform rotate-90': expandedParents.has(parent.id) }"
                    fill="none" 
                    stroke="currentColor" 
                    viewBox="0 0 24 24"
                  >
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>
                  </svg>
                </button>
                
                <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-800">
                  父分块
                </span>
                
                <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                  知识库 {{ parent.kb_id }}
                </span>
                
                <span class="text-xs text-gray-500">
                  {{ parent.child_count }} 个子分块
                </span>
              </div>
              
              <h3 class="text-lg font-medium text-gray-900 mb-2">{{ parent.meta_summary || '无摘要' }}</h3>
              
              <div class="flex flex-wrap gap-2 mb-3">
                <span
                  v-for="tag in parent.meta_tags"
                  :key="tag"
                  class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-800"
                >
                  {{ tag }}
                </span>
                <span v-if="parent.meta_tags.length === 0" class="text-xs text-gray-500">无标签</span>
              </div>
              
              <p class="text-sm text-gray-700 mb-3">{{ parent.content_preview || parent.content }}</p>
              
              <div class="text-sm text-gray-500">
                创建时间: {{ formatTime(parent.creation_time) }}
              </div>
            </div>

            <!-- 子分块列表 -->
            <div v-if="expandedParents.has(parent.id) && parent.children" class="ml-8 border-l-2 border-gray-200">
              <div v-for="child in parent.children" :key="child.id" class="p-4 bg-gray-50 border-b border-gray-200 last:border-b-0">
                <div class="flex items-center gap-3 mb-2">
                  <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800">
                    子分块
                  </span>
                </div>
                
                <p class="text-sm text-gray-700 mb-2">{{ child.content_preview || child.content }}</p>
                
                <div class="flex flex-wrap gap-2 mb-2">
                  <span
                    v-for="tag in child.meta_tags"
                    :key="tag"
                    class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-800"
                  >
                    {{ tag }}
                  </span>
                </div>
                
                <div class="text-xs text-gray-500">
                  创建时间: {{ formatTime(child.creation_time) }}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </main>
</template>

<style scoped>
.line-clamp-3 {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
