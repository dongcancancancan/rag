<script setup lang="ts">
import { ref } from 'vue'
import UploadPanel from '../components/UploadPanel.vue'
import ChatBox from '../components/chatBox.vue'

const currentKbId = ref<number | null>(null);

const handleKbSelected = (kbId: number | null) => {
    currentKbId.value = kbId;
};
</script>

<template>
  <main class="flex h-screen bg-[#F2F2F7] p-4 md:p-6 gap-6 font-sans relative">
    <!-- 顶部导航按钮 -->
    <div class="absolute top-6 right-6 z-50 flex items-center gap-2">
      <!-- Weaviate浏览器按钮 -->
      <router-link to="/weaviate-explorer" class="p-2 bg-white/80 rounded-full shadow-sm hover:bg-white transition-all text-gray-600 hover:text-blue-500 group relative">
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"></path>
          <polyline points="3.27 6.96 12 12.01 20.73 6.96"></polyline>
          <line x1="12" y1="22.08" x2="12" y2="12"></line>
        </svg>
        <span class="absolute top-full right-0 mt-2 px-2 py-1 text-xs bg-gray-800 text-white rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap">
          向量分块浏览器
        </span>
      </router-link>
      
      <!-- 设置按钮 -->
      <router-link to="/settings" class="p-2 bg-white/80 rounded-full shadow-sm hover:bg-white transition-all text-gray-600 hover:text-blue-500 group relative">
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.09a2 2 0 0 1-1-1.74v-.47a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.39a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"></path>
          <circle cx="12" cy="12" r="3"></circle>
        </svg>
        <span class="absolute top-full right-0 mt-2 px-2 py-1 text-xs bg-gray-800 text-white rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap">
          设置
        </span>
      </router-link>
    </div>

    <!-- 左侧上传面板 -->
    <div class="w-full md:w-[320px] lg:w-[360px] flex-shrink-0 bg-white/80 backdrop-blur-xl rounded-[20px] shadow-sm border border-white/40 overflow-hidden transition-all duration-300">
      <UploadPanel @kb-selected="handleKbSelected" />
    </div>

    <!-- 右侧聊天窗口 -->
    <div class="flex-1 bg-white/80 backdrop-blur-xl rounded-[20px] shadow-sm border border-white/40 overflow-hidden relative">
      <ChatBox :kb-id="currentKbId" />
    </div>
  </main>
</template>
