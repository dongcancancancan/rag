export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
}

export interface Citation {
  doc_id: string;
  score: number;
  content: string;
  metadata?: Record<string, any>;
}

export interface UploadResponse {
  message: string;
  filename?: string;
  doc_id?: number;
}

export interface ChatRequest {
  query: string;
  kb_id?: number;
  filters?: Record<string, any>;
}

export interface ChatResponse {
  answer: string;
  citations: Citation[];
}

export interface KnowledgeBase {
  id: number;
  name: string;
  description?: string;
  created_at?: string;
}

export interface Document {
  id: number;
  filename: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  error_message?: string;
  created_at?: string;
  kb_id: number;
}
