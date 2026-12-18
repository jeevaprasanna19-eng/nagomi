import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowDown,
  Brain,
  Database,
  Menu,
  Sparkles,
} from 'lucide-react'
import { Sidebar } from '@/components/sidebar/Sidebar'
import { WelcomeScreen } from '@/components/chat/WelcomeScreen'
import { MessageBubble } from '@/components/chat/MessageBubble'
import { ChatComposer } from '@/components/chat/ChatComposer'
import { FilePreviewDialog } from '@/components/chat/FilePreviewDialog'
import { MemoryDialog } from '@/components/memory/MemoryDialog'
import { SettingsDialog } from '@/components/settings/SettingsDialog'
import { Badge } from '@/components/ui/badge'
import { useAuth } from '@/context/AuthContext'
import {
  ApiError,
  conversationApi,
  fileApi,
  memoryApi,
  settingsApi,
  streamChat,
} from '@/services/api'
import type {
  ContextMetadataEvent,
  Conversation,
  Memory,
  MemoryCategory,
  Message,
  UploadedFile,
  UserSettings,
} from '@/types'

interface PendingUpload {
  tempId: string
  name: string
  progress: number
}

export function DashboardPage() {
  const { user, setUser, logout } = useAuth()

  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null)
  const [allMessages, setAllMessages] = useState<Message[]>([])
  const [searchQuery, setSearchQuery] = useState('')
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)

  const [composerValue, setComposerValue] = useState('')
  const [attachments, setAttachments] = useState<UploadedFile[]>([])
  const [pendingUploads, setPendingUploads] = useState<PendingUpload[]>([])
  const [uploadError, setUploadError] = useState<string | null>(null)

  const [isStreaming, setIsStreaming] = useState(false)
  const [streamingStatus, setStreamingStatus] = useState<string | null>(null)
  const [streamingAssistantId, setStreamingAssistantId] = useState<string | null>(null)
  const [contextMeta, setContextMeta] = useState<ContextMetadataEvent | null>(null)
  const [chatError, setChatError] = useState<string | null>(null)

  const [memories, setMemories] = useState<Memory[]>([])
  const [memoryDialogOpen, setMemoryDialogOpen] = useState(false)
  const [memoryDraft, setMemoryDraft] = useState('')

  const [settings, setSettings] = useState<UserSettings | null>(null)
  const [settingsDialogOpen, setSettingsDialogOpen] = useState(false)
  const [previewFileId, setPreviewFileId] = useState<string | null>(null)

  const [showScrollBottom, setShowScrollBottom] = useState(false)
  const scrollContainerRef = useRef<HTMLDivElement | null>(null)
  const abortControllerRef = useRef<AbortController | null>(null)

  const loadConversations = useCallback(async (query?: string) => {
    const list = await conversationApi.list(query)
    setConversations(list)
  }, [])

  const loadMemories = useCallback(async () => {
    const list = await memoryApi.list()
    setMemories(list)
  }, [])

  const loadSettings = useCallback(async () => {
    const s = await settingsApi.get()
    setSettings(s)
  }, [])

  useEffect(() => {
    void loadConversations()
    void loadMemories()
    void loadSettings()
  }, [loadConversations, loadMemories, loadSettings])

  useEffect(() => {
    const handle = setTimeout(() => {
      void loadConversations(searchQuery)
    }, 180)
    return () => clearTimeout(handle)
  }, [searchQuery, loadConversations])

  const loadConversationDetail = useCallback(async (conversationId: string) => {
    setChatError(null)
    setActiveConversationId(conversationId)
    const detail = await conversationApi.listMessages(conversationId, true)
    setAllMessages(detail)
  }, [])

  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'smooth') => {
    const el = scrollContainerRef.current
    if (!el) return
    el.scrollTo({ top: el.scrollHeight, behavior })
  }, [])

  const handleScroll = () => {
    const el = scrollContainerRef.current
    if (!el) return
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
    setShowScrollBottom(distanceFromBottom > 140)
  }

  // Visible active messages & sibling map for branch switcher
  const activeMessages = useMemo(
    () =>
      allMessages
        .filter((m) => m.is_active && m.status !== 'superseded')
        .sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime()),
    [allMessages]
  )

  const siblingsByMessageId = useMemo(() => {
    const byParent = new Map<string, Message[]>()
    for (const msg of allMessages) {
      if (msg.role === 'assistant' && msg.parent_message_id) {
        const group = byParent.get(msg.parent_message_id) ?? []
        group.push(msg)
        byParent.set(msg.parent_message_id, group)
      }
    }
    const result = new Map<string, Message[]>()
    for (const msg of activeMessages) {
      if (msg.role === 'assistant' && msg.parent_message_id) {
        result.set(msg.id, byParent.get(msg.parent_message_id) ?? [msg])
      }
    }
    return result
  }, [allMessages, activeMessages])

  const currentConversation = useMemo(
    () => conversations.find((c) => c.id === activeConversationId) ?? null,
    [conversations, activeConversationId]
  )

  const handleNewChat = () => {
    abortControllerRef.current?.abort()
    setIsStreaming(false)
    setStreamingStatus(null)
    setActiveConversationId(null)
    setAllMessages([])
    setAttachments([])
    setContextMeta(null)
    setChatError(null)
  }

  const handleFilesSelected = async (files: FileList | File[]) => {
    setUploadError(null)
    const fileArray = Array.from(files)

    for (const file of fileArray) {
      const tempId = `${file.name}-${Date.now()}-${Math.random()}`
      setPendingUploads((prev) => [...prev, { tempId, name: file.name, progress: 0 }])
      try {
        const uploaded = await fileApi.upload(
          file,
          activeConversationId ?? undefined,
          (progress) => {
            setPendingUploads((prev) =>
              prev.map((item) => (item.tempId === tempId ? { ...item, progress } : item))
            )
          }
        )
        setAttachments((prev) => [...prev, uploaded])
      } catch (err) {
        setUploadError(err instanceof ApiError ? err.detail : `Failed to upload ${file.name}`)
      } finally {
        setPendingUploads((prev) => prev.filter((item) => item.tempId !== tempId))
      }
    }
  }

  const handleRemoveAttachment = async (fileId: string) => {
    setAttachments((prev) => prev.filter((f) => f.id !== fileId))
    try {
      await fileApi.remove(fileId)
    } catch {
      // Ignore if already removed
    }
  }

  const runStream = async (options: {
    conversationId: string | null
    content?: string
    attachmentIds?: string[]
    editMessageId?: string
    regenerateMessageId?: string
    optimisticUserContent?: string
  }) => {
    setChatError(null)
    setIsStreaming(true)
    setStreamingStatus('Assembling context...')

    const tempAssistantId = `temp-assistant-${Date.now()}`
    const tempUserId = options.optimisticUserContent ? `temp-user-${Date.now()}` : null

    if (options.optimisticUserContent && tempUserId) {
      const nowIso = new Date().toISOString()
      const optimisticUser: Message = {
        id: tempUserId,
        conversation_id: options.conversationId ?? 'pending',
        role: 'user',
        content: options.optimisticUserContent,
        created_at: nowIso,
        updated_at: nowIso,
        status: 'completed',
        branch_index: 0,
        is_active: true,
        attachments: attachments.map((a) => ({
          id: a.id,
          original_filename: a.original_filename,
          content_type: a.content_type,
          file_ext: a.file_ext,
          size_bytes: a.size_bytes,
          extraction_status: a.extraction_status,
          created_at: a.created_at,
        })),
      }
      const optimisticAssistant: Message = {
        id: tempAssistantId,
        conversation_id: options.conversationId ?? 'pending',
        role: 'assistant',
        content: '',
        created_at: new Date(Date.now() + 1).toISOString(),
        updated_at: nowIso,
        status: 'streaming',
        parent_message_id: tempUserId,
        branch_index: 0,
        is_active: true,
        attachments: [],
      }
      setStreamingAssistantId(tempAssistantId)
      setAllMessages((prev) => [...prev, optimisticUser, optimisticAssistant])
      setTimeout(() => scrollToBottom('smooth'), 40)
    } else if (options.regenerateMessageId || options.editMessageId) {
      const nowIso = new Date().toISOString()
      const placeholderAssistant: Message = {
        id: tempAssistantId,
        conversation_id: options.conversationId ?? 'pending',
        role: 'assistant',
        content: '',
        created_at: nowIso,
        updated_at: nowIso,
        status: 'streaming',
        branch_index: 0,
        is_active: true,
        attachments: [],
      }
      setStreamingAssistantId(tempAssistantId)
      setAllMessages((prev) => {
        const filtered = options.regenerateMessageId
          ? prev.map((m) =>
              m.id === options.regenerateMessageId ? { ...m, is_active: false } : m
            )
          : prev
        return [...filtered, placeholderAssistant]
      })
    }

    const controller = new AbortController()
    abortControllerRef.current = controller

    try {
      await streamChat(
        {
          conversation_id: options.conversationId,
          content: options.content,
          attachment_ids: options.attachmentIds ?? [],
          edit_message_id: options.editMessageId,
          regenerate_message_id: options.regenerateMessageId,
          enable_thinking: settings?.preferences.enable_thinking ?? false,
        },
        {
          onStatus: (msg) => setStreamingStatus(msg),
          onContext: (meta) => {
            setContextMeta(meta)
            setActiveConversationId(meta.conversation_id)
          },
          onReasoning: (delta) => {
            setAllMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? { ...m, reasoning_content: (m.reasoning_content ?? '') + delta }
                  : m
              )
            )
          },
          onDelta: (delta) => {
            setStreamingStatus('Streaming response...')
            setAllMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + delta } : m
              )
            )
          },
          onDone: async (payload) => {
            setActiveConversationId(payload.conversation_id)
            const refreshed = await conversationApi.listMessages(payload.conversation_id, true)
            setAllMessages(refreshed)
            await loadConversations(searchQuery)
            setTimeout(() => scrollToBottom('smooth'), 60)
          },
          onError: async (errPayload) => {
            setChatError(errPayload.message)
            if (errPayload.assistant_message?.conversation_id) {
              setActiveConversationId(errPayload.assistant_message.conversation_id)
              const refreshed = await conversationApi.listMessages(
                errPayload.assistant_message.conversation_id,
                true
              )
              setAllMessages(refreshed)
              await loadConversations(searchQuery)
            }
          },
        },
        controller.signal
      )
    } catch (err) {
      if ((err as Error).name === 'AbortError') {
        if (activeConversationId) {
          const refreshed = await conversationApi.listMessages(activeConversationId, true)
          setAllMessages(refreshed)
        }
      } else {
        setChatError(
          err instanceof ApiError
            ? err.detail
            : 'Connection to NAGOMI streaming endpoint failed.'
        )
        setAllMessages((prev) => prev.filter((m) => m.id !== tempAssistantId))
      }
    } finally {
      setIsStreaming(false)
      setStreamingStatus(null)
      setStreamingAssistantId(null)
      abortControllerRef.current = null
    }
  }

  const handleSend = async () => {
    const trimmed = composerValue.trim()
    if (!trimmed && attachments.length === 0) return

    const finalContent =
      trimmed || `Please review the attached file(s): ${attachments.map((a) => a.original_filename).join(', ')}`
    const attachmentIds = attachments.map((a) => a.id)

    setComposerValue('')
    setAttachments([])

    await runStream({
      conversationId: activeConversationId,
      content: finalContent,
      attachmentIds,
      optimisticUserContent: finalContent,
    })
  }

  const handleEditMessage = async (messageId: string, newContent: string) => {
    if (!activeConversationId) return
    await runStream({
      conversationId: activeConversationId,
      content: newContent,
      editMessageId: messageId,
    })
  }

  const handleRegenerate = async (messageId: string) => {
    if (!activeConversationId) return
    await runStream({
      conversationId: activeConversationId,
      regenerateMessageId: messageId,
    })
  }

  const handleRetryError = async (errMsg: Message) => {
    if (!activeConversationId) return
    await runStream({
      conversationId: activeConversationId,
      regenerateMessageId: errMsg.id,
    })
  }

  const handleDeleteMessage = async (messageId: string) => {
    await conversationApi.deleteMessage(messageId)
    if (activeConversationId) {
      const refreshed = await conversationApi.listMessages(activeConversationId, true)
      setAllMessages(refreshed)
      await loadConversations(searchQuery)
    }
  }

  const handleFeedback = async (messageId: string, feedback: 'up' | 'down' | null) => {
    const updated = await conversationApi.setFeedback(messageId, feedback)
    setAllMessages((prev) => prev.map((m) => (m.id === updated.id ? updated : m)))
  }

  const handleSelectBranch = async (messageId: string) => {
    const refreshed = await conversationApi.activateBranch(messageId)
    setAllMessages(refreshed)
  }

  const handleRenameConversation = async (id: string, title: string) => {
    const updated = await conversationApi.rename(id, title)
    setConversations((prev) => prev.map((c) => (c.id === id ? updated : c)))
  }

  const handleDeleteConversation = async (id: string) => {
    await conversationApi.remove(id)
    setConversations((prev) => prev.filter((c) => c.id !== id))
    if (activeConversationId === id) {
      handleNewChat()
    }
  }

  const handleCreateMemory = async (payload: {
    memory_content: string
    memory_category: MemoryCategory
    approved: boolean
  }) => {
    const created = await memoryApi.create({
      ...payload,
      source_conversation_id: activeConversationId,
    })
    setMemories((prev) => [created, ...prev])
    setMemoryDraft('')
  }

  const handleUpdateMemory = async (
    id: string,
    payload: { memory_content?: string; memory_category?: MemoryCategory; approved?: boolean }
  ) => {
    const updated = await memoryApi.update(id, payload)
    setMemories((prev) => prev.map((m) => (m.id === id ? updated : m)))
  }

  const handleDeleteMemory = async (id: string) => {
    await memoryApi.remove(id)
    setMemories((prev) => prev.filter((m) => m.id !== id))
  }

  if (!user) return null

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[#F5EBDD] text-[#30251F]">
      <Sidebar
        user={user}
        conversations={conversations}
        activeConversationId={activeConversationId}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        onSelectConversation={(id) => void loadConversationDetail(id)}
        onNewChat={handleNewChat}
        onRenameConversation={(id, title) => void handleRenameConversation(id, title)}
        onDeleteConversation={(id) => void handleDeleteConversation(id)}
        onOpenMemory={() => setMemoryDialogOpen(true)}
        onOpenSettings={() => setSettingsDialogOpen(true)}
        onLogout={() => void logout()}
        memoryCount={memories.filter((m) => m.approved).length}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
      />

      {/* Main chat workspace */}
      <main className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-[#593A2B]/15 bg-[#FFFCF7]/90 px-4 backdrop-blur-sm">
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-lg p-1.5 text-[#593A2B] hover:bg-[#F5EBDD] md:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="truncate text-sm font-semibold text-[#30251F] sm:text-base">
              {currentConversation ? currentConversation.title : 'NAGOMI Assistant'}
            </h1>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {contextMeta && (
              <Badge
                variant="secondary"
                className="hidden items-center gap-1.5 sm:inline-flex"
                title="Context engineering token & memory telemetry"
              >
                <Database className="h-3 w-3 text-[#722F37]" />
                <span>
                  {contextMeta.estimated_prompt_tokens}/{contextMeta.token_budget} tok
                  {contextMeta.memories_used > 0
                    ? ` · ${contextMeta.memories_used} mem`
                    : ''}
                  {contextMeta.has_summary ? ' · summarized' : ''}
                </span>
              </Badge>
            )}
            <button
              type="button"
              onClick={() => setMemoryDialogOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#593A2B]/20 bg-[#F5EBDD] px-2.5 py-1 text-xs font-medium text-[#30251F] hover:border-[#722F37]/40"
            >
              <Brain className="h-3.5 w-3.5 text-[#722F37]" />
              <span className="hidden sm:inline">Memories</span>
            </button>
          </div>
        </header>

        {/* Scrollable Message Area */}
        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          className="relative flex-1 overflow-y-auto px-3 py-6 sm:px-6"
        >
          {activeMessages.length === 0 ? (
            <WelcomeScreen
              onSelectPrompt={(prompt) => {
                setComposerValue(prompt)
              }}
            />
          ) : (
            <div className="mx-auto flex max-w-4xl flex-col gap-5 pb-4">
              {currentConversation?.summary && (
                <div className="rounded-xl border border-[#593A2B]/15 bg-[#FFFCF7]/75 px-4 py-2.5 text-xs text-[#593A2B]">
                  <span className="font-semibold text-[#722F37]">Context Summary Active: </span>
                  <span>{currentConversation.summary}</span>
                </div>
              )}

              {activeMessages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  siblings={siblingsByMessageId.get(msg.id) ?? []}
                  isStreamingThis={msg.id === streamingAssistantId}
                  onCopy={(text) => void navigator.clipboard.writeText(text)}
                  onEdit={(id, content) => void handleEditMessage(id, content)}
                  onDelete={(id) => void handleDeleteMessage(id)}
                  onRegenerate={(id) => void handleRegenerate(id)}
                  onRetryError={(errMsg) => void handleRetryError(errMsg)}
                  onFeedback={(id, fb) => void handleFeedback(id, fb)}
                  onSelectBranch={(id) => void handleSelectBranch(id)}
                  onSaveToMemory={(text) => {
                    setMemoryDraft(text)
                    setMemoryDialogOpen(true)
                  }}
                  onPreviewFile={(fileId) => setPreviewFileId(fileId)}
                />
              ))}
            </div>
          )}

          {showScrollBottom && (
            <button
              type="button"
              onClick={() => scrollToBottom('smooth')}
              aria-label="Scroll to bottom"
              className="sticky bottom-3 left-1/2 -translate-x-1/2 rounded-full border border-[#593A2B]/25 bg-[#FFFCF7] p-2 text-[#593A2B] shadow-card hover:bg-[#F5EBDD]"
            >
              <ArrowDown className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Footer Streaming Status + Composer */}
        <div className="shrink-0 bg-gradient-to-t from-[#F5EBDD] via-[#F5EBDD] to-transparent px-3 pb-4 pt-2 sm:px-6">
          {(streamingStatus || chatError) && (
            <div className="mx-auto mb-2 flex max-w-4xl items-center justify-between gap-2 px-1 text-xs">
              {streamingStatus && (
                <div className="flex items-center gap-1.5 text-[#593A2B]">
                  <Sparkles className="h-3.5 w-3.5 animate-pulse text-[#722F37]" />
                  <span>{streamingStatus}</span>
                </div>
              )}
              {chatError && (
                <span className="font-medium text-[#722F37]" role="alert">
                  {chatError}
                </span>
              )}
            </div>
          )}

          <ChatComposer
            value={composerValue}
            onChange={setComposerValue}
            onSend={() => void handleSend()}
            onStopStreaming={() => abortControllerRef.current?.abort()}
            onFilesSelected={(files) => void handleFilesSelected(files)}
            onRemoveAttachment={(id) => void handleRemoveAttachment(id)}
            onPreviewFile={(fileId) => setPreviewFileId(fileId)}
            attachments={attachments}
            pendingUploads={pendingUploads}
            uploadError={uploadError}
            isStreaming={isStreaming}
          />
        </div>
      </main>

      <MemoryDialog
        open={memoryDialogOpen}
        onOpenChange={setMemoryDialogOpen}
        memories={memories}
        initialDraftContent={memoryDraft}
        onCreateMemory={handleCreateMemory}
        onUpdateMemory={handleUpdateMemory}
        onDeleteMemory={handleDeleteMemory}
      />

      <SettingsDialog
        open={settingsDialogOpen}
        onOpenChange={setSettingsDialogOpen}
        user={user}
        settings={settings}
        onUserUpdated={setUser}
        onSettingsUpdated={setSettings}
        onOpenMemories={() => setMemoryDialogOpen(true)}
        onLogout={() => void logout()}
      />

      <FilePreviewDialog
        fileId={previewFileId}
        onOpenChange={(open) => {
          if (!open) setPreviewFileId(null)
        }}
      />
    </div>
  )
}
