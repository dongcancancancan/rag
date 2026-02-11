<script setup lang="ts">
import { ref } from 'vue';
import axios from 'axios';
import { marked } from 'marked';
import type { ChatMessage } from '@/types';

// 从环境变量获取API基础URL
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const props = defineProps<{
  kbId: number | null
}>();

const messages = ref<ChatMessage[]>([]);
const inputContent = ref('');
const loading = ref(false);

const sendMessage = async () => {
  if (!inputContent.value.trim()) return;

  // 添加用户消息
  messages.value.push({ role: 'user', content: inputContent.value });
  const query = inputContent.value;
  inputContent.value = '';
  loading.value = true;

  try {
    const res = await axios.post(`${API_BASE_URL}/chat`, {
      query: query,
      kb_id: props.kbId, // 传递当前选中的 kb_id
      filters: {}
    });
    
    // 添加助手消息
    messages.value.push({
      role: 'assistant',
      content: res.data.answer,
      citations: res.data.citations
    });
  } catch (error) {
    console.error(error);
    messages.value.push({ role: 'assistant', content: "系统出错了，请稍后再试。" });
  } finally {
    loading.value = false;
  }
};

const renderMarkdown = (text: string) => {
  return marked(text);
};
</script>

<template>
  <div class="flex flex-col h-full">
    <!-- 顶部标题栏 -->
    <div class="h-16 flex items-center justify-between px-6 border-b border-gray-100 bg-white/50 backdrop-blur-md sticky top-0 z-10">
      <div class="flex items-center space-x-3">
        <div class="w-2.5 h-2.5 rounded-full bg-[#FF3B30]"></div>
        <div class="w-2.5 h-2.5 rounded-full bg-[#FFCC00]"></div>
        <div class="w-2.5 h-2.5 rounded-full bg-[#34C759]"></div>
      </div>
      <div class="text-[15px] font-semibold text-[#1C1C1E]">知识库助手</div>
      <div class="w-8"></div> <!-- 占位保持居中 -->
    </div>

    <!-- 消息区域 -->
    <div class="flex-1 overflow-y-auto p-6 space-y-6 custom-scrollbar bg-[#F2F2F7]/30">
      <div v-if="messages.length === 0" class="flex flex-col items-center justify-center h-full text-[#8E8E93] space-y-4">
        <div class="w-20 h-20 bg-[#F2F2F7] rounded-full flex items-center justify-center mb-2">
          <svg class="w-10 h-10 text-[#007AFF]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"></path>
          </svg>
        </div>
        <p class="text-[15px]">我是您的智能助手，请问有什么可以帮您？</p>
      </div>

      <div v-for="(msg, idx) in messages" :key="idx" 
           :class="['flex w-full', msg.role === 'user' ? 'justify-end' : 'justify-start']">
        
        <!-- 消息气泡 -->
        <div :class="[
          'max-w-[80%] rounded-[20px] px-5 py-3.5 shadow-sm text-[15px] leading-relaxed relative group',
          msg.role === 'user' 
            ? 'bg-[#007AFF] text-white rounded-br-[4px]' 
            : 'bg-white text-[#1C1C1E] rounded-bl-[4px] border border-gray-100'
        ]">
          <!-- Markdown 内容 -->
          <div class="prose prose-sm max-w-none" 
               :class="msg.role === 'user' ? 'prose-invert' : ''"
               v-html="renderMarkdown(msg.content)">
          </div>
          
          <!-- 引用来源 -->
          <div v-if="msg.citations && msg.citations.length" class="mt-3 pt-3 border-t border-dashed"
               :class="msg.role === 'user' ? 'border-white/20' : 'border-gray-200'">
            <p class="text-[12px] font-medium mb-2 opacity-80 flex items-center">
              <svg class="w-3.5 h-3.5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1"></path>
              </svg>
              参考来源
            </p>
            <div class="space-y-1.5">
              <div v-for="cite in msg.citations" :key="cite.doc_id" 
                   class="text-[12px] p-2 rounded-[8px] flex items-start space-x-2 transition-colors"
                   :class="msg.role === 'user' ? 'bg-white/10 hover:bg-white/20' : 'bg-[#F2F2F7] hover:bg-[#E5E5EA]'">
                 <span class="font-mono text-[10px] opacity-60 mt-0.5 min-w-[32px]">{{ cite.score.toFixed(2) }}</span>
                 <span class="truncate opacity-90">{{ cite.content }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="loading" class="flex justify-start w-full">
        <div class="bg-white px-5 py-4 rounded-[20px] rounded-bl-[4px] shadow-sm border border-gray-100 flex items-center space-x-1.5">
          <div class="w-2 h-2 bg-[#8E8E93] rounded-full animate-bounce" style="animation-delay: 0ms"></div>
          <div class="w-2 h-2 bg-[#8E8E93] rounded-full animate-bounce" style="animation-delay: 150ms"></div>
          <div class="w-2 h-2 bg-[#8E8E93] rounded-full animate-bounce" style="animation-delay: 300ms"></div>
        </div>
      </div>
    </div>

    <!-- 输入区域 -->
    <div class="p-6 bg-white/80 backdrop-blur-xl border-t border-gray-100">
      <div class="relative flex items-end gap-3 bg-[#F2F2F7] p-1.5 rounded-[24px] border border-transparent focus-within:border-[#007AFF]/30 focus-within:bg-white focus-within:shadow-[0_4px_20px_rgba(0,0,0,0.08)] transition-all duration-300">
        <input 
          v-model="inputContent"
          @keydown.enter="sendMessage"
          type="text" 
          class="flex-1 bg-transparent border-none focus:ring-0 px-4 py-3 text-[15px] placeholder-[#8E8E93] text-[#1C1C1E] h-[48px]"
          placeholder="输入您的问题..."
        />
        <button 
          @click="sendMessage"
          :disabled="loading || !inputContent.trim()"
          class="w-[42px] h-[42px] rounded-full flex items-center justify-center flex-shrink-0 transition-all duration-200"
          :class="inputContent.trim() ? 'bg-[#007AFF] text-white shadow-md hover:scale-105 active:scale-95' : 'bg-[#D1D1D6] text-white cursor-not-allowed'"
        >
          <svg class="w-5 h-5 ml-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 12h14M12 5l7 7-7 7"></path>
          </svg>
        </button>
      </div>
      <p class="text-center text-[11px] text-[#AEAEB2] mt-3">
        内容由 AI 生成，可能存在错误，请核对重要信息。
      </p>
    </div>
  </div>
</template>
