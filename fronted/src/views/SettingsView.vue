<template>
  <div class="settings-container">
    <div class="header">
      <h1>模型配置</h1>
      <router-link to="/" class="back-link">返回首页</router-link>
    </div>

    <div class="config-section">
      <h2>LLM 配置 (对话模型)</h2>
      <div class="form-group">
        <label>API Key:</label>
        <input v-model="config.llm_api_key" type="password" placeholder="sk-..." />
      </div>
      <div class="form-group">
        <label>Base URL:</label>
        <input v-model="config.llm_base_url" placeholder="https://api.deepseek.com" />
      </div>
      <div class="form-group">
        <label>Model Name:</label>
        <input v-model="config.llm_model_name" placeholder="deepseek-chat" />
      </div>
    </div>

    <div class="config-section">
      <h2>Embedding 配置 (向量化模型)</h2>
      <div class="form-group">
        <label>API Key (留空使用本地模型):</label>
        <input v-model="config.embedding_api_key" type="password" placeholder="sk-..." />
      </div>
      <div class="form-group">
        <label>Base URL:</label>
        <input v-model="config.embedding_base_url" placeholder="https://api.openai.com/v1" />
      </div>
      <div class="form-group">
        <label>Model Name:</label>
        <input v-model="config.embedding_model_name" placeholder="text-embedding-3-small" />
      </div>
    </div>

    <div class="config-section">
      <h2>Rerank 配置 (重排序模型)</h2>
      <div class="form-group">
        <label>API Key (留空使用本地模型):</label>
        <input v-model="config.rerank_api_key" type="password" placeholder="sk-..." />
      </div>
      <div class="form-group">
        <label>Base URL:</label>
        <input v-model="config.rerank_base_url" placeholder="https://api.siliconflow.cn/v1/rerank" />
      </div>
      <div class="form-group">
        <label>Model Name:</label>
        <input v-model="config.rerank_model_name" placeholder="BAAI/bge-reranker-v2-m3" />
      </div>
    </div>

    <div class="actions">
      <button @click="saveConfig" :disabled="saving">
        {{ saving ? '保存中...' : '保存配置' }}
      </button>
      <span v-if="message" :class="{ 'success': isSuccess, 'error': !isSuccess }">{{ message }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'

const config = ref({
  llm_api_key: '',
  llm_base_url: '',
  llm_model_name: '',
  embedding_api_key: '',
  embedding_base_url: '',
  embedding_model_name: '',
  rerank_api_key: '',
  rerank_base_url: '',
  rerank_model_name: ''
})

const saving = ref(false)
const message = ref('')
const isSuccess = ref(true)

// API URL (assuming backend is on same host port 8000)
const API_BASE = 'http://localhost:8000'

onMounted(async () => {
  try {
    const res = await fetch(`${API_BASE}/config`)
    if (res.ok) {
      const data = await res.json()
      config.value = data
    } else {
      console.error('Failed to load config')
    }
  } catch (e) {
    console.error('Error loading config:', e)
  }
})

const saveConfig = async () => {
  saving.value = true
  message.value = ''
  try {
    const res = await fetch(`${API_BASE}/config`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(config.value)
    })
    
    if (res.ok) {
      isSuccess.value = true
      message.value = '配置已保存!'
    } else {
      isSuccess.value = false
      message.value = '保存失败'
    }
  } catch (e) {
    isSuccess.value = false
    message.value = '保存出错: ' + e
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.settings-container {
  max-width: 800px;
  margin: 0 auto;
  padding: 2rem;
  font-family: Arial, sans-serif;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 2rem;
}

.back-link {
  color: #646cff;
  text-decoration: none;
}

.config-section {
  background: #f9f9f9;
  padding: 1.5rem;
  border-radius: 8px;
  margin-bottom: 2rem;
  border: 1px solid #eee;
}

h2 {
  font-size: 1.2rem;
  margin-bottom: 1rem;
  color: #333;
}

.form-group {
  margin-bottom: 1rem;
}

label {
  display: block;
  margin-bottom: 0.5rem;
  font-weight: 500;
  color: #666;
}

input {
  width: 100%;
  padding: 0.5rem;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 1rem;
  box-sizing: border-box;
}

input:focus {
  border-color: #646cff;
  outline: none;
}

.actions {
  display: flex;
  align-items: center;
  gap: 1rem;
}

button {
  background: #646cff;
  color: white;
  border: none;
  padding: 0.8rem 2rem;
  border-radius: 4px;
  cursor: pointer;
  font-size: 1rem;
}

button:disabled {
  background: #ccc;
  cursor: not-allowed;
}

.success {
  color: green;
}

.error {
  color: red;
}
</style>
