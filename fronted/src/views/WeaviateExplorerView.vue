<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'

interface Chunk {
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
  score?: number
}

interface Statistics {
  total_chunks: number
  kb_distribution: Record<string, number>
  class_name: string
  weaviate_url: string
  connected: boolean
}

const route = useRoute()
const chunks = ref<Chunk[]>([])
const statistics = ref<Statistics | null>(null)
const loading = ref(false)
const searchQuery = ref('')
const selectedKbId = ref<string>('all')
const currentPage = ref(1)
const itemsPerPage = ref(20)
const totalItems = ref(0)
const showDetailModal = ref(false)
const selectedChunk = ref<Chunk | null>(null)

// 计算分页后的数据
const paginatedChunks = computed(() => {
  const start = (currentPage.value - 1) * itemsPerPage.value
  const end = start + itemsPerPage.value
  return chunks.value.slice(start, end)
})

// 计算总页数
const totalPages = computed(() => {
  return Math.ceil(totalItems.value / itemsPerPage.value)
})

// 获取统计信息
const fetchStatistics = async () => {
  try {
    const response = await fetch('http://localhost:8000/weaviate/statistics')
    if (!response.ok) throw new Error('获取统计信息失败')
    statistics.value = await response.json()
  } catch (error) {
    console.error('获取统计信息失败:', error)
  }
}

// 获取分块数据
const fetchChunks = async () => {
  loading.value = true
  try {
    let url = 'http://localhost:8000/weaviate/chunks?'
    const params = new URLSearchParams()
    params.append('limit', '1000') // 获取足够多的数据用于前端分页
    if (selectedKbId.value !== 'all') {
      params.append('kb_id', selectedKbId.value)
    }
    
    const response = await fetch(url + params.toString())
    if (!response.ok) throw new Error('获取分块数据失败')
    
    const data = await response.json()
    chunks.value = data.chunks
    totalItems.value = data.total
  } catch (error) {
    console.error('获取分块数据失败:', error)
    chunks.value = []
  } finally {
    loading.value = false
  }
}

// 搜索分块
const searchChunks = async () => {
  if (!searchQuery.value.trim()) {
    fetchChunks()
    return
  }
  
  loading.value = true
  try {
    const response = await fetch(`http://localhost:8000/weaviate/search?query=${encodeURIComponent(searchQuery.value)}&limit=100`)
    if (!response.ok) throw new Error('搜索失败')
    
    const data = await response.json()
    chunks.value = data.chunks
    totalItems.value = data.total
  } catch (error) {
    console.error('搜索失败:', error)
    chunks.value = []
  } finally {
    loading.value = false
  }
}

// 查看分块详情
const viewChunkDetail = async (chunkId: string) => {
  try {
    const response = await fetch(`http://localhost:8000/weaviate/chunks/${chunkId}`)
    if (!response.ok) throw new Error('获取详情失败')
    
    selectedChunk.value = await response.json()
    showDetailModal.value = true
  } catch (error) {
    console.error('获取分块详情失败:', error)
  }
}

// 格式化时间戳
const formatTime = (timestamp: number) => {
  if (!timestamp) return '未知'
  return new Date(timestamp * 1000).toLocaleString('zh-CN')
}

// 获取知识库选项
const kbOptions = computed(() => {
  const options = [{ value: 'all', label: '全部知识库' }]
  if (statistics.value?.kb_distribution) {
    Object.entries(statistics.value.kb_distribution).forEach(([kbId, count]) => {
      options.push({ value: kbId, label: `知识库 ${kbId} (${count}个分块)` })
    })
  }
  return options
})

// 初始化
onMounted(() => {
  fetchStatistics()
  fetchChunks()
})
</script>

<template>
  <main class="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-4 md:p-6 font-sans">
    <!-- 头部 -->
    <div class="max-w-7xl mx-auto">
      <div class="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
        <div>
          <h1 class="text-3xl font-bold text-gray-800 mb-2">Weaviate 向量分块浏览器</h1>
          <p class="text-gray-600">查看和分析存储在 Weaviate 中的向量分块、父子关系和元数据</p>
        </div>
        
        <div class="flex items-center gap-2">
          <div class="px-3 py-1.5 bg-white rounded-lg border border-gray-200 shadow-sm">
            <div class="flex items-center gap-2">
              <div class="w-2 h-2 rounded-full" :class="statistics?.connected ? 'bg-green-500' : 'bg-red-500'"></div>
              <span class="text-sm text-gray-700">
                {{ statistics?.connected ? '已连接' : '未连接' }}
              </span>
            </div>
          </div>
          <div class="px-3 py-1.5 bg-white rounded-lg border border-gray-200 shadow-sm">
            <span class="text-sm text-gray-700">
              总分块: <span class="font-semibold">{{ statistics?.total_chunks || 0 }}</span>
            </span>
          </div>
        </div>
      </div>

      <!-- 统计卡片 -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div class="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <div class="flex items-center justify-between mb-3">
            <h3 class="font-medium text-gray-700">连接状态</h3>
            <div class="w-3 h-3 rounded-full" :class="statistics?.connected ? 'bg-green-500' : 'bg-red-500'"></div>
          </div>
          <p class="text-2xl font-bold text-gray-800">{{ statistics?.connected ? '正常' : '异常' }}</p>
          <p class="text-sm text-gray-500 mt-1 truncate">{{ statistics?.weaviate_url }}</p>
        </div>
        
        <div class="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <div class="flex items-center justify-between mb-3">
            <h3 class="font-medium text-gray-700">总分块数</h3>
            <svg class="w-5 h-5 text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
            </svg>
          </div>
          <p class="text-2xl font-bold text-gray-800">{{ statistics?.total_chunks || 0 }}</p>
          <p class="text-sm text-gray-500 mt-1">向量数据库中的分块总数</p>
        </div>
        
        <div class="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <div class="flex items-center justify-between mb-3">
            <h3 class="font-medium text-gray-700">知识库分布</h3>
            <svg class="w-5 h-5 text-purple-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"></path>
            </svg>
          </div>
          <p class="text-2xl font-bold text-gray-800">{{ Object.keys(statistics?.kb_distribution || {}).length }}</p>
          <p class="text-sm text-gray-500 mt-1">不同知识库数量</p>
        </div>
      </div>

      <!-- 搜索和过滤 -->
      <div class="bg-white rounded-xl p-5 shadow-sm border border-gray-100 mb-6">
        <div class="flex flex-col md:flex-row gap-4">
          <div class="flex-1">
            <div class="relative">
              <input
                v-model="searchQuery"
                @keyup.enter="searchChunks"
                type="text"
                placeholder="搜索分块内容..."
                class="w-full pl-10 pr-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all"
              >
              <svg class="absolute left-3 top-3.5 w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"></path>
              </svg>
            </div>
          </div>
          
          <div class="w-full md:w-64">
            <select
              v-model="selectedKbId"
              @change="fetchChunks"
              class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all bg-white"
            >
              <option v-for="option in kbOptions" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </div>
          
          <button
            @click="searchChunks"
            class="px-6 py-3 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 transition-all flex items-center justify-center gap-2"
          >
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"></path>
            </svg>
            搜索
          </button>
          
          <button
            @click="fetchChunks"
            class="px-6 py-3 bg-gray-100 text-gray-700 font-medium rounded-lg hover:bg-gray-200 focus:ring-2 focus:ring-gray-500 focus:ring-offset-2 transition-all"
          >
            刷新
          </button>
        </div>
      </div>

      <!-- 加载状态 -->
      <div v-if="loading" class="flex justify-center items-center py-12">
        <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>

      <!-- 分块列表 -->
      <div v-else class="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full">
            <thead class="bg-gray-50">
              <tr>
                <th class="px-6 py-4 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">ID</th>
                <th class="px-6 py-4 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">内容预览</th>
                <th class="px-6 py-4 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">来源</th>
                <th class="px-6 py-4 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">知识库</th>
                <th class="px-6 py-4 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">创建时间</th>
                <th class="px-6 py-4 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">操作</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
              <tr v-for="chunk in paginatedChunks" :key="chunk.id" class="hover:bg-gray-50 transition-colors">
                <td class="px-6 py-4 whitespace-nowrap">
                  <div class="text-sm font-mono text-gray-900 truncate max-w-[120px]">{{ chunk.id }}</div>
                </td>
                <td class="px-6 py-4">
                  <div class="text-sm text-gray-900 line-clamp-2">{{ chunk.content_preview || chunk.content }}</div>
                </td>
                <td class="px-6 py-4 whitespace-nowrap">
                  <div class="text-sm text-gray-900">{{ chunk.source }}</div>
                  <div v-if="chunk.parent_id" class="text-xs text-gray-500">父ID: {{ chunk.parent_id }}</div>
                </td>
                <td class="px-6 py-4 whitespace-nowrap">
                  <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                    知识库 {{ chunk.kb_id }}
                  </span>
                </td>
                <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                  {{ formatTime(chunk.creation_time) }}
                </td>
                <td class="px-6 py-4 whitespace-nowrap text-sm font-medium">
                  <button
                    @click="viewChunkDetail(chunk.id)"
                    class="text-blue-600 hover:text-blue-900 transition-colors"
                  >
                    查看详情
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 空状态 -->
        <div v-if="chunks.length === 0" class="text-center py-12">
          <svg class="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
          </svg>
          <h3 class="mt-2 text-sm font-medium text-gray-900">暂无数据</h3>
          <p class="mt-1 text-sm text-gray-500">没有找到匹配的分块数据</p>
        </div>

        <!-- 分页 -->
        <div v-if="chunks.length > 0" class="px-6 py-4 border-t border-gray-100 flex items-center justify-between">
          <div class="text-sm text-gray-700">
            显示 {{ Math.min((currentPage - 1) * itemsPerPage + 1, totalItems) }} 到 {{ Math.min(currentPage * itemsPerPage, totalItems) }} 条，共 {{ totalItems }} 条
          </div>
          <div class="flex items-center space-x-2">
            <button
              @click="currentPage = Math.max(1, currentPage - 1)"
              :disabled="currentPage === 1"
              class="px-3 py-1.5 border border-gray-300 rounded-md text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              上一页
            </button>
            <span class="text-sm text-gray-700">
              第 {{ currentPage }} 页 / 共 {{ totalPages }} 页
            </span>
            <button
              @click="currentPage = Math.min(totalPages, currentPage + 1)"
              :disabled="currentPage === totalPages"
              class="px-3 py-1.5 border border-gray-300 rounded-md text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              下一页
            </button>
          </div>
        </div>
      </div>

      <!-- 分块详情模态框 -->
      <div v-if="showDetailModal" class="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
        <div class="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[90vh] overflow-hidden">
          <div class="p-6 border-b border-gray-200 flex items-center justify-between">
            <h3 class="text-xl font-bold text-gray-800">分块详情</h3>
            <button
              @click="showDetailModal = false"
              class="p-2 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <svg class="w-5 h-5 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
              </svg>
            </button>
          </div>
          
          <div class="p-6 overflow-y-auto max-h-[calc(90vh-120px)]">
            <div v-if="selectedChunk" class="space-y-6">
              <!-- 基本信息 -->
              <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div class="space-y-4">
                  <div>
                    <h4 class="text-sm font-medium text-gray-500 mb-1">分块ID</h4>
                    <p class="font-mono text-sm bg-gray-50 p-3 rounded-lg">{{ selectedChunk.id }}</p>
                  </div>
                  <div>
                    <h4 class="text-sm font-medium text-gray-500 mb-1">来源文件</h4>
                    <p class="text-sm text-gray-900">{{ selectedChunk.source }}</p>
                  </div>
                  <div>
                    <h4 class="text-sm font-medium text-gray-500 mb-1">知识库ID</h4>
                    <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                      知识库 {{ selectedChunk.kb_id }}
                    </span>
                  </div>
                </div>
                
                <div class="space-y-4">
                  <div>
                    <h4 class="text-sm font-medium text-gray-500 mb-1">父分块ID</h4>
                    <p class="font-mono text-sm bg-gray-50 p-3 rounded-lg">{{ selectedChunk.parent_id || '无' }}</p>
                  </div>
                  <div>
                    <h4 class="text-sm font-medium text-gray-500 mb-1">创建时间</h4>
                    <p class="text-sm text-gray-900">{{ formatTime(selectedChunk.creation_time) }}</p>
                  </div>
                  <div v-if="selectedChunk.meta_year">
                    <h4 class="text-sm font-medium text-gray-500 mb-1">年份</h4>
                    <p class="text-sm text-gray-900">{{ selectedChunk.meta_year }}</p>
                  </div>
                </div>
              </div>

              <!-- 元数据 -->
              <div>
                <h4 class="text-sm font-medium text-gray-500 mb-3">元数据</h4>
                <div class="bg-gray-50 rounded-xl p-4">
                  <div class="mb-3">
                    <h5 class="text-xs font-medium text-gray-500 mb-1">摘要</h5>
                    <p class="text-sm text-gray-900">{{ selectedChunk.meta_summary || '无' }}</p>
                  </div>
                  <div>
                    <h5 class="text-xs font-medium text-gray-500 mb-1">标签</h5>
                    <div class="flex flex-wrap gap-2">
                      <span
                        v-for="tag in selectedChunk.meta_tags"
                        :key="tag"
                        class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-800"
                      >
                        {{ tag }}
                      </span>
                      <span v-if="selectedChunk.meta_tags.length === 0" class="text-sm text-gray-500">无标签</span>
                    </div>
                  </div>
                </div>
              </div>

              <!-- 父分块内容 -->
              <div v-if="selectedChunk.parent_content">
                <h4 class="text-sm font-medium text-gray-500 mb-3">父分块内容</h4>
                <div class="bg-blue-50 border border-blue-100 rounded-xl p-4">
                  <p class="text-sm text-gray-900 whitespace-pre-wrap">{{ selectedChunk.parent_content }}</p>
                </div>
              </div>

              <!-- 分块内容 -->
              <div>
                <h4 class="text-sm font-medium text-gray-500 mb-3">分块内容</h4>
                <div class="bg-gray-900 text-gray-100 rounded-xl p-4 font-mono text-sm overflow-x-auto">
                  <pre class="whitespace-pre-wrap">{{ selectedChunk.content }}</pre>
                </div>
              </div>

              <!-- 兄弟分块 (同父分块下的其他子块) -->
              <div v-if="selectedChunk.siblings && selectedChunk.siblings.length > 0">
                <h4 class="text-sm font-medium text-gray-500 mb-3 mt-6">同父分块下的其他子块 ({{ selectedChunk.siblings.length }})</h4>
                <div class="grid grid-cols-1 gap-3">
                  <div 
                    v-for="sibling in selectedChunk.siblings" 
                    :key="sibling.id"
                    class="border border-gray-200 rounded-lg p-3 hover:bg-gray-50 transition-colors"
                  >
                    <div class="flex items-center justify-between mb-2">
                      <span class="text-xs font-mono text-gray-500 bg-gray-100 px-2 py-0.5 rounded">{{ sibling.id }}</span>
                      <button 
                        @click="viewChunkDetail(sibling.id)"
                        class="text-xs text-blue-600 hover:text-blue-800"
                      >
                        查看
                      </button>
                    </div>
                    <p class="text-xs text-gray-700 line-clamp-2">{{ sibling.content }}</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
          
          <div class="p-6 border-t border-gray-200 flex justify-end">
            <button
              @click="showDetailModal = false"
              class="px-6 py-2.5 bg-gray-100 text-gray-700 font-medium rounded-lg hover:bg-gray-200 focus:ring-2 focus:ring-gray-500 focus:ring-offset-2 transition-all"
            >
              关闭
            </button>
          </div>
        </div>
      </div>
    </div>
  </main>
</template>

<style scoped>
.line-clamp-2 {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.max-w-7xl {
  max-width: 80rem;
}
</style>
