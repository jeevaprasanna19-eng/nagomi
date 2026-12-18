export interface User {
  id: string
  full_name: string
  email: string
  created_at: string
  updated_at: string
}

export interface AuthResponse {
  user: User
  access_token: string
  token_type: string
  expires_at: string
}

export interface MessageAttachment {
  id: string
  original_filename: string
  content_type: string
  file_ext: string
  size_bytes: number
  extraction_status: string
  created_at: string
}

export interface Message {
  id: string
  conversation_id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  created_at: string
  updated_at: string
  status: 'streaming' | 'completed' | 'error' | 'superseded' | 'cancelled'
  parent_message_id?: string | null
  branch_index: number
  is_active: boolean
  feedback?: 'up' | 'down' | null
  model_name?: string | null
  prompt_tokens?: number | null
  completion_tokens?: number | null
  total_tokens?: number | null
  reasoning_content?: string | null
  error_message?: string | null
  attachments: MessageAttachment[]
}

export interface ConversationSummary {
  id: string
  conversation_id: string
  summary: string
  covered_until_message_id?: string | null
  summarized_message_count: number
  created_at: string
  updated_at: string
}

export interface Conversation {
  id: string
  title: string
  summary?: string | null
  created_at: string
  updated_at: string
  message_count: number
}

export interface ConversationDetail extends Conversation {
  messages: Message[]
  summaries: ConversationSummary[]
}

export type MemoryCategory =
  | 'language'
  | 'style'
  | 'project'
  | 'technical'
  | 'instruction'
  | 'general'

export interface Memory {
  id: string
  memory_content: string
  memory_category: MemoryCategory
  approved: boolean
  source_conversation_id?: string | null
  created_at: string
  updated_at: string
}

export interface MemorySuggestion {
  memory_content: string
  memory_category: MemoryCategory
}

export interface UploadedFile {
  id: string
  original_filename: string
  content_type: string
  file_ext: string
  size_bytes: number
  extraction_status: string
  extracted_preview?: string | null
  chunk_count: number
  conversation_id?: string | null
  message_id?: string | null
  created_at: string
}

export interface UserPreferences {
  preferred_language: string
  response_style: 'balanced' | 'concise' | 'detailed' | 'technical'
  context_window_budget: number
  recent_messages_limit: number
  enable_memory: boolean
  enable_auto_summary: boolean
  enable_thinking: boolean
}

export interface UserSettings {
  id: string
  user_id: string
  theme: string
  preferences: UserPreferences
  created_at: string
  updated_at: string
}

export interface ContextMetadataEvent {
  conversation_id: string
  user_message_id: string
  assistant_message_id: string
  estimated_prompt_tokens: number
  token_budget: number
  memories_used: number
  doc_chunks_used: number
  has_summary: boolean
  summary_triggered: boolean
  recent_messages_count: number
  historical_messages_count: number
}
