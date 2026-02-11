<script setup lang="ts">
import { ref, onMounted, watch } from 'vue';
import axios from 'axios';
import type { UploadResponse, KnowledgeBase, Document } from '@/types';

const emit = defineEmits<{
  (e: 'kb-selected', kbId: number | null): void
}>();

// --- 状态变量 ---
const files = ref<File[]>([]);
const uploadStatus = ref<'idle' | 'uploading' | 'success' | 'error'>('idle');
const uploadMessage = ref('');
const supportedFormats = ['.pdf', '.docx', '.pptx', '.txt', '.md'];
const acceptFormats = '.pdf,.docx,.pptx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.openxmlformats-officedocument.presentationml.presentation,text/plain,text/markdown';
const fileInputRef = ref<HTMLInputElement | null>(null);

const kbList = ref<KnowledgeBase[]>([]);
const selectedKbId = ref<number | null>(null);
const documents = ref<Document[]>([]);

// 模态框控制
const showCreateModal = ref(false);
const newKbName = ref('');
const newKbDesc = ref('');
const createKbLoading = ref(false);

// --- 知识库管理 ---

// 获取知识库列表
const fetchKbList = async () => {
  try {
    const res = await axios.get('http://localhost:8000/kb');
    kbList.value = res.data;
    // 如果有知识库但未选中，默认选第一个? 或者保持 null
    if (kbList.value.length > 0 && !selectedKbId.value) {
        // Optional: select first one by default
        // selectedKbId.value = kbList.value[0].id;
        // handleKbChange();
    }
  } catch (error) {
    console.error('Failed to fetch KB list:', error);
  }
};

// 创建知识库
const createKb = async () => {
    if (!newKbName.value.trim()) return;
    createKbLoading.value = true;
    try {
        const res = await axios.post('http://localhost:8000/kb', {
            name: newKbName.value,
            description: newKbDesc.value
        });
        kbList.value.push(res.data);
        selectedKbId.value = res.data.id;
        handleKbChange();
        showCreateModal.value = false;
        newKbName.value = '';
        newKbDesc.value = '';
    } catch (error: any) {
        console.error('Failed to create KB:', error);
        if (error.response && error.response.status === 400) {
            alert(error.response.data.detail || '创建失败，可能是名称重复');
        } else {
            alert('创建失败，请稍后重试');
        }
    } finally {
        createKbLoading.value = false;
    }
};

// 切换知识库
const handleKbChange = async () => {
    documents.value = [];
    emit('kb-selected', selectedKbId.value);
    
    if (selectedKbId.value) {
        await fetchDocuments(selectedKbId.value);
    }
};

// 获取文档列表
const fetchDocuments = async (kbId: number) => {
    try {
        const res = await axios.get(`http://localhost:8000/kb/${kbId}/documents`);
        documents.value = res.data;
    } catch (error) {
        console.error('Failed to fetch documents:', error);
    }
};

// 轮询检查文档状态 (简单实现)
const startStatusPolling = () => {
    setInterval(() => {
        if (selectedKbId.value) {
            fetchDocuments(selectedKbId.value);
        }
    }, 5000); // 5秒轮询一次
};


// --- 文件上传逻辑 ---

const handleFileSelect = (event: Event) => {
  const input = event.target as HTMLInputElement;
  if (input.files) {
    files.value = Array.from(input.files);
  }
};

const uploadFiles = async () => {
  if (!selectedKbId.value) {
    uploadMessage.value = '请先选择知识库';
    uploadStatus.value = 'error';
    return;
  }

  if (files.value.length === 0) {
    uploadMessage.value = '请先选择文件';
    uploadStatus.value = 'error';
    return;
  }

  uploadStatus.value = 'uploading';
  uploadMessage.value = `正在上传 ${files.value.length} 个文件...`;

  const uploadPromises = files.value.map(async (file, index) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('kb_id', selectedKbId.value!.toString());

    try {
      const response = await axios.post('http://localhost:8000/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      return { success: true, filename: file.name, message: response.data.message };
    } catch (error) {
      console.error(`文件 ${file.name} 上传失败:`, error);
      return { success: false, filename: file.name, message: '上传失败' };
    }
  });

  try {
    const results = await Promise.all(uploadPromises);
    const successful = results.filter(r => r.success);
    const failed = results.filter(r => !r.success);

    if (failed.length === 0) {
      uploadStatus.value = 'success';
      uploadMessage.value = `所有文件上传成功 (${successful.length}/${files.value.length})`;
    } else if (successful.length === 0) {
      uploadStatus.value = 'error';
      uploadMessage.value = '所有文件上传失败';
    } else {
      uploadStatus.value = 'success';
      uploadMessage.value = `部分文件上传成功 (${successful.length}/${files.value.length})，${failed.length} 个文件失败`;
    }
    
    // 清空文件列表并刷新文档列表
    files.value = [];
    // 使用 ref 来清空文件输入
    if (fileInputRef.value) {
      fileInputRef.value.value = '';
    }
    if (selectedKbId.value) {
        fetchDocuments(selectedKbId.value);
    }

  } catch (error) {
    console.error('上传过程出错:', error);
    uploadStatus.value = 'error';
    uploadMessage.value = '上传过程出错，请重试';
  }
};

const removeFile = (index: number) => {
  files.value.splice(index, 1);
};

const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

onMounted(() => {
    fetchKbList();
    startStatusPolling();
});

</script>

<template>
  <div class="flex flex-col h-full overflow-y-auto custom-scrollbar relative">
    <div class="p-6">
      <div class="mb-6">
        <h1 class="text-[22px] font-semibold text-[#1C1C1E] tracking-tight mb-1">知识库管理</h1>
        <p class="text-[15px] text-[#8E8E93]">创建、选择知识库并上传文档</p>
      </div>

      <!-- 知识库选择与创建 -->
      <div class="bg-white rounded-[18px] p-6 mb-6 shadow-[0_2px_12px_rgba(0,0,0,0.04)] border border-gray-100">
        <div class="mb-5">
            <div class="flex justify-between items-center mb-3 pl-1">
                <label class="text-[13px] font-medium text-[#8E8E93] uppercase tracking-wide">
                    当前知识库
                </label>
                <button @click="showCreateModal = true" class="text-[13px] text-[#007AFF] font-medium hover:text-[#005bb5]">
                    + 新建
                </button>
            </div>
            
            <select 
                v-model="selectedKbId" 
                @change="handleKbChange"
                class="w-full p-3 bg-[#F2F2F7]/50 border border-[#E5E5EA] rounded-[12px] text-[15px] text-[#1C1C1E] focus:outline-none focus:border-[#007AFF] transition-colors appearance-none"
            >
                <option :value="null" disabled>请选择知识库</option>
                <option v-for="kb in kbList" :key="kb.id" :value="kb.id">
                    {{ kb.name }}
                </option>
            </select>
        </div>

        <div v-if="selectedKbId">
            <h3 class="text-[13px] font-medium text-[#8E8E93] uppercase tracking-wide mb-3 pl-1">已有文档</h3>
            <div v-if="documents.length > 0" class="space-y-2 mb-5 max-h-[200px] overflow-y-auto pr-1">
                <div v-for="doc in documents" :key="doc.id" class="flex items-center justify-between p-3 bg-[#F2F2F7]/30 rounded-[12px]">
                    <span class="text-[14px] text-[#1C1C1E] truncate max-w-[180px]" :title="doc.filename">{{ doc.filename }}</span>
                    <span :class="[
                        'text-[10px] font-medium px-2 py-0.5 rounded-full',
                        doc.status === 'completed' ? 'bg-[#34C759]/10 text-[#34C759]' : 
                        doc.status === 'processing' ? 'bg-[#007AFF]/10 text-[#007AFF]' : 
                        doc.status === 'failed' ? 'bg-[#FF3B30]/10 text-[#FF3B30]' : 'bg-[#8E8E93]/10 text-[#8E8E93]'
                    ]">
                        {{ doc.status }}
                    </span>
                </div>
            </div>
            <div v-else class="mb-5 text-center text-[13px] text-[#8E8E93] py-4 bg-[#F2F2F7]/30 rounded-[12px]">
                暂无文档
            </div>
        </div>
      </div>

      <!-- 上传区域 -->
      <div v-if="selectedKbId" class="bg-white rounded-[18px] p-6 mb-6 shadow-[0_2px_12px_rgba(0,0,0,0.04)] border border-gray-100">
        <div class="mb-5">
          <label class="block text-[13px] font-medium text-[#8E8E93] uppercase tracking-wide mb-3 pl-1">
            上传新文档
          </label>
          <div class="w-full">
            <label for="fileInputElement" class="group flex flex-col items-center justify-center w-full h-48 border border-dashed border-[#C7C7CC] rounded-[14px] cursor-pointer bg-[#F2F2F7]/50 hover:bg-[#F2F2F7] hover:border-[#007AFF] transition-all duration-200">
              <div class="flex flex-col items-center justify-center pt-5 pb-6">
                <div class="w-12 h-12 bg-white rounded-full shadow-sm flex items-center justify-center mb-3 group-hover:scale-110 transition-transform duration-200">
                  <svg class="w-6 h-6 text-[#007AFF]" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"></path>
                  </svg>
                </div>
                <p class="mb-1 text-[15px] font-medium text-[#1C1C1E]">
                  点击或拖拽上传
                </p>
                <p class="text-[13px] text-[#8E8E93]">{{ supportedFormats.join(', ') }}</p>
              </div>
              <input 
                id="fileInputElement"
                ref="fileInputRef"
                type="file" 
                multiple 
                :accept="acceptFormats"
                @change="handleFileSelect"
                class="hidden"
              />
            </label>
          </div>
        </div>

        <!-- 文件列表 -->
        <div v-if="files.length > 0" class="mb-5">
          <h3 class="text-[13px] font-medium text-[#8E8E93] uppercase tracking-wide mb-3 pl-1">待上传列表 ({{ files.length }})</h3>
          <div class="space-y-2">
            <div v-for="(file, index) in files" :key="index" 
                class="flex items-center justify-between p-3 bg-[#F2F2F7]/50 rounded-[12px] group hover:bg-[#F2F2F7] transition-colors">
              <div class="flex items-center space-x-3 overflow-hidden">
                <div class="w-8 h-8 bg-white rounded-lg flex items-center justify-center shadow-sm flex-shrink-0">
                  <svg class="w-4 h-4 text-[#007AFF]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
                  </svg>
                </div>
                <div class="min-w-0">
                  <p class="font-medium text-[14px] text-[#1C1C1E] truncate">{{ file.name }}</p>
                  <p class="text-[12px] text-[#8E8E93]">{{ formatFileSize(file.size) }}</p>
                </div>
              </div>
              <button 
                @click="removeFile(index)"
                class="p-1.5 text-[#8E8E93] hover:text-[#FF3B30] hover:bg-white rounded-full transition-all opacity-0 group-hover:opacity-100"
              >
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                </svg>
              </button>
            </div>
          </div>
        </div>

        <!-- 上传按钮 -->
        <button 
          @click="uploadFiles"
          :disabled="uploadStatus === 'uploading' || files.length === 0"
          :class="[
            'w-full py-3.5 rounded-[14px] font-semibold text-[15px] transition-all duration-200 shadow-sm active:scale-[0.98]',
            uploadStatus === 'uploading' || files.length === 0
              ? 'bg-[#E5E5EA] text-[#8E8E93] cursor-not-allowed'
              : 'bg-[#007AFF] text-white hover:bg-[#0077ED] shadow-[#007AFF]/20'
          ]"
        >
          <span v-if="uploadStatus === 'uploading'" class="flex items-center justify-center">
            <svg class="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            处理中...
          </span>
          <span v-else>
            开始上传
          </span>
        </button>

        <!-- 状态反馈 -->
        <div v-if="uploadMessage" class="mt-4">
          <div :class="[
            'px-4 py-3 rounded-[12px] text-[13px] font-medium flex items-center',
            uploadStatus === 'success' 
              ? 'bg-[#34C759]/10 text-[#34C759]'
              : uploadStatus === 'error'
              ? 'bg-[#FF3B30]/10 text-[#FF3B30]'
              : 'bg-[#007AFF]/10 text-[#007AFF]'
          ]">
            <span>{{ uploadMessage }}</span>
          </div>
        </div>
      </div>

      <!-- 提示卡片 -->
      <div class="bg-[#F2F2F7]/50 rounded-[18px] p-5 border border-transparent">
        <h3 class="text-[13px] font-medium text-[#8E8E93] uppercase tracking-wide mb-3">使用指南</h3>
        <div class="space-y-3">
          <div class="flex items-start">
            <div class="w-1.5 h-1.5 rounded-full bg-[#007AFF] mt-1.5 mr-2.5 flex-shrink-0"></div>
            <p class="text-[13px] text-[#3A3A3C] leading-relaxed">请先选择或创建一个知识库。</p>
          </div>
          <div class="flex items-start">
            <div class="w-1.5 h-1.5 rounded-full bg-[#007AFF] mt-1.5 mr-2.5 flex-shrink-0"></div>
            <p class="text-[13px] text-[#3A3A3C] leading-relaxed">上传后系统将自动解析文档内容，并关联到当前知识库。</p>
          </div>
        </div>
      </div>
    </div>

    <!-- 创建知识库 Modal -->
    <div v-if="showCreateModal" class="absolute inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm">
        <div class="bg-white rounded-[20px] p-6 w-[85%] max-w-[320px] shadow-2xl animate-scale-in">
            <h3 class="text-[17px] font-semibold text-[#1C1C1E] mb-4 text-center">新建知识库</h3>
            
            <div class="space-y-4">
                <div>
                    <input 
                        v-model="newKbName"
                        type="text" 
                        placeholder="知识库名称"
                        class="w-full p-3 bg-[#F2F2F7] rounded-[12px] text-[15px] focus:outline-none focus:ring-2 focus:ring-[#007AFF]/50"
                    />
                </div>
                <div>
                    <textarea 
                        v-model="newKbDesc"
                        placeholder="描述 (可选)"
                        rows="3"
                        class="w-full p-3 bg-[#F2F2F7] rounded-[12px] text-[15px] focus:outline-none focus:ring-2 focus:ring-[#007AFF]/50 resize-none"
                    ></textarea>
                </div>
            </div>

            <div class="flex gap-3 mt-6">
                <button 
                    @click="showCreateModal = false"
                    class="flex-1 py-3 text-[15px] font-medium text-[#8E8E93] bg-[#F2F2F7] rounded-[12px] hover:bg-[#E5E5EA] transition-colors"
                >
                    取消
                </button>
                <button 
                    @click="createKb"
                    :disabled="createKbLoading || !newKbName.trim()"
                    class="flex-1 py-3 text-[15px] font-medium text-white bg-[#007AFF] rounded-[12px] hover:bg-[#0077ED] disabled:opacity-50 transition-colors"
                >
                    {{ createKbLoading ? '创建中...' : '创建' }}
                </button>
            </div>
        </div>
    </div>

  </div>
</template>

<style scoped>
@keyframes scale-in {
    from { transform: scale(0.9); opacity: 0; }
    to { transform: scale(1); opacity: 1; }
}
.animate-scale-in {
    animation: scale-in 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}
</style>
