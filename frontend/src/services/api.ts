import type {
  AuthResponse,
  ContextMetadataEvent,
  Conversation,
  ConversationDetail,
  Memory,
  MemoryCategory,
  MemorySuggestion,
  Message,
  UploadedFile,
  User,
  UserPreferences,
  UserSettings,
} from '@/types'

const RAW_BASE = import.meta.env.VITE_API_BASE_URL as string | undefined
const API_BASE = RAW_BASE ? RAW_BASE.replace(/\/$/, '') : ''

let inMemoryToken: string | null = null

export function setAuthToken(token: string | null) {
  inMemoryToken = token
}

export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
    this.detail = detail
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  if (inMemoryToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${inMemoryToken}`)
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  })

  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') {
        detail = data.detail
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new ApiError(response.status, detail)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

export const authApi = {
  register(payload: {
    full_name: string
    email: string
    password: string
    confirm_password: string
    accept_terms: boolean
  }) {
    return request<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  login(payload: { email: string; password: string; remember_me: boolean }) {
    return request<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  logout() {
    return request<{ message: string }>('/api/auth/logout', { method: 'POST' })
  },
  me() {
    return request<User>('/api/auth/me')
  },
  forgotPassword(email: string) {
    return request<{ message: string; reset_token?: string | null }>(
      '/api/auth/forgot-password',
      {
        method: 'POST',
        body: JSON.stringify({ email }),
      }
    )
  },
  resetPassword(payload: {
    token: string
    new_password: string
    confirm_password: string
  }) {
    return request<{ message: string }>('/api/auth/reset-password', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  updateProfile(full_name: string) {
    return request<User>('/api/auth/profile', {
      method: 'PATCH',
      body: JSON.stringify({ full_name }),
    })
  },
  changePassword(payload: {
    current_password: string
    new_password: string
    confirm_password: string
  }) {
    return request<{ message: string }>('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
}

export const conversationApi = {
  list(search?: string) {
    const query = search ? `?search=${encodeURIComponent(search)}` : ''
    return request<Conversation[]>(`/api/conversations${query}`)
  },
  create(title = 'New Conversation') {
    return request<Conversation>('/api/conversations', {
      method: 'POST',
      body: JSON.stringify({ title }),
    })
  },
  get(id: string) {
    return request<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}`)
  },
  rename(id: string, title: string) {
    return request<Conversation>(`/api/conversations/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    })
  },
  remove(id: string) {
    return request<{ message: string }>(`/api/conversations/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    })
  },
  listMessages(conversationId: string, includeSuperseded = false) {
    return request<Message[]>(
      `/api/conversations/${encodeURIComponent(conversationId)}/messages?include_superseded=${includeSuperseded}`
    )
  },
  editMessage(messageId: string, content: string) {
    return request<Message>(`/api/messages/${encodeURIComponent(messageId)}`, {
      method: 'PATCH',
      body: JSON.stringify({ content }),
    })
  },
  deleteMessage(messageId: string) {
    return request<{ message: string }>(`/api/messages/${encodeURIComponent(messageId)}`, {
      method: 'DELETE',
    })
  },
  setFeedback(messageId: string, feedback: 'up' | 'down' | null) {
    return request<Message>(`/api/messages/${encodeURIComponent(messageId)}/feedback`, {
      method: 'PATCH',
      body: JSON.stringify({ feedback }),
    })
  },
  activateBranch(messageId: string) {
    return request<Message[]>(`/api/messages/${encodeURIComponent(messageId)}/activate`, {
      method: 'POST',
    })
  },
}

export const memoryApi = {
  list(params?: { search?: string; approved?: boolean; category?: string }) {
    const query = new URLSearchParams()
    if (params?.search) query.set('search', params.search)
    if (params?.approved !== undefined) query.set('approved', String(params.approved))
    if (params?.category) query.set('category', params.category)
    const qs = query.toString()
    return request<Memory[]>(`/api/memories${qs ? `?${qs}` : ''}`)
  },
  create(payload: {
    memory_content: string
    memory_category: MemoryCategory
    approved?: boolean
    source_conversation_id?: string | null
  }) {
    return request<Memory>('/api/memories', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  update(
    id: string,
    payload: {
      memory_content?: string
      memory_category?: MemoryCategory
      approved?: boolean
    }
  ) {
    return request<Memory>(`/api/memories/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },
  remove(id: string) {
    return request<{ message: string }>(`/api/memories/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    })
  },
  suggest(text: string, conversationId?: string) {
    return request<MemorySuggestion[]>('/api/memories/suggest', {
      method: 'POST',
      body: JSON.stringify({ text, conversation_id: conversationId }),
    })
  },
}

export const fileApi = {
  upload(
    file: File,
    conversationId?: string,
    onProgress?: (percent: number) => void
  ): Promise<UploadedFile> {
    return new Promise((resolve, reject) => {
      const formData = new FormData()
      formData.append('file', file)
      if (conversationId) {
        formData.append('conversation_id', conversationId)
      }

      const xhr = new XMLHttpRequest()
      xhr.open('POST', `${API_BASE}/api/files/upload`)
      xhr.withCredentials = true
      if (inMemoryToken) {
        xhr.setRequestHeader('Authorization', `Bearer ${inMemoryToken}`)
      }

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && onProgress) {
          onProgress(Math.round((event.loaded / event.total) * 100))
        }
      }

      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as UploadedFile)
          } catch {
            reject(new ApiError(xhr.status, 'Invalid response from upload endpoint'))
          }
        } else {
          let detail = `Upload failed (${xhr.status})`
          try {
            const parsed = JSON.parse(xhr.responseText)
            if (parsed?.detail) detail = String(parsed.detail)
          } catch {
            // ignore
          }
          reject(new ApiError(xhr.status, detail))
        }
      }

      xhr.onerror = () => {
        reject(new ApiError(0, 'Network error while uploading file'))
      }

      xhr.send(formData)
    })
  },
  get(fileId: string) {
    return request<UploadedFile>(`/api/files/${encodeURIComponent(fileId)}`)
  },
  remove(fileId: string) {
    return request<{ message: string }>(`/api/files/${encodeURIComponent(fileId)}`, {
      method: 'DELETE',
    })
  },
  contentUrl(fileId: string) {
    return `${API_BASE}/api/files/${encodeURIComponent(fileId)}/content`
  },
}

export const settingsApi = {
  get() {
    return request<UserSettings>('/api/settings')
  },
  update(payload: { theme?: string; preferences?: UserPreferences }) {
    return request<UserSettings>('/api/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },
}

export interface StreamCallbacks {
  onStatus?: (message: string) => void
  onContext?: (metadata: ContextMetadataEvent) => void
  onReasoning?: (delta: string) => void
  onDelta?: (delta: string) => void
  onDone?: (payload: {
    conversation_id: string
    user_message: Message
    assistant_message: Message
    conversation_title: string
  }) => void
  onError?: (error: { message: string; code?: string; assistant_message?: Message }) => void
}

export async function streamChat(
  payload: {
    conversation_id?: string | null
    content?: string
    attachment_ids?: string[]
    edit_message_id?: string
    regenerate_message_id?: string
    enable_thinking?: boolean
  },
  callbacks: StreamCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const headers = new Headers({
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  })
  if (inMemoryToken) {
    headers.set('Authorization', `Bearer ${inMemoryToken}`)
  }

  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: 'POST',
    headers,
    credentials: 'include',
    body: JSON.stringify(payload),
    signal,
  })

  if (!response.ok) {
    let detail = `Chat request failed (${response.status})`
    try {
      const data = await response.json()
      if (data?.detail) detail = String(data.detail)
    } catch {
      // ignore
    }
    throw new ApiError(response.status, detail)
  }

  if (!response.body) {
    throw new ApiError(500, 'Streaming body unavailable from server')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  const processEventBlock = (rawBlock: string) => {
    const lines = rawBlock.split(/\r?\n/)
    let eventName = 'message'
    const dataLines: string[] = []
    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim())
      }
    }
    if (dataLines.length === 0) return

    const rawJson = dataLines.join('\n')
    try {
      const parsed = JSON.parse(rawJson)
      switch (eventName) {
        case 'status':
          callbacks.onStatus?.(parsed.message ?? '')
          break
        case 'context':
          callbacks.onContext?.(parsed as ContextMetadataEvent)
          break
        case 'reasoning':
          callbacks.onReasoning?.(parsed.delta ?? '')
          break
        case 'delta':
          callbacks.onDelta?.(parsed.delta ?? '')
          break
        case 'done':
          callbacks.onDone?.(parsed)
          break
        case 'error':
          callbacks.onError?.(parsed)
          break
        default:
          break
      }
    } catch {
      // Ignore malformed keepalive lines
    }
  }

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split(/\r?\n\r?\n/)
    buffer = blocks.pop() ?? ''
    for (const block of blocks) {
      if (block.trim()) {
        processEventBlock(block)
      }
    }
  }

  if (buffer.trim()) {
    processEventBlock(buffer)
  }
}
