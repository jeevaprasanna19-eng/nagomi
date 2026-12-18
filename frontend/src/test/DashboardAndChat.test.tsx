import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { WelcomeScreen } from '@/components/chat/WelcomeScreen'
import { Sidebar } from '@/components/sidebar/Sidebar'
import { MessageBubble } from '@/components/chat/MessageBubble'
import { ChatComposer } from '@/components/chat/ChatComposer'
import { MemoryDialog } from '@/components/memory/MemoryDialog'
import type { Conversation, Memory, Message, User } from '@/types'

const sampleUser: User = {
  id: 'u1',
  full_name: 'Ren Takahashi',
  email: 'ren@example.com',
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
}

const sampleConversations: Conversation[] = [
  {
    id: 'c1',
    title: 'Nemotron Context Design',
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    message_count: 4,
  },
]

describe('Dashboard, Sidebar, Welcome Screen, and Chat Controls', () => {
  it('renders official welcome screen text and clickable prompt suggestions', async () => {
    const user = userEvent.setup()
    const onSelectPrompt = vi.fn()
    render(<WelcomeScreen onSelectPrompt={onSelectPrompt} />)

    expect(screen.getByText('Welcome to NAGOMI')).toBeInTheDocument()
    expect(
      screen.getByText('Your conversations, remembered with intelligence.')
    ).toBeInTheDocument()

    await user.click(screen.getByText('Explain a complex topic.'))
    expect(onSelectPrompt).toHaveBeenCalledTimes(1)
  })

  it('renders collapsible sidebar with logo, search, history, memory, settings, and logout', async () => {
    const user = userEvent.setup()
    const onToggleCollapse = vi.fn()
    const onNewChat = vi.fn()
    const onOpenMemory = vi.fn()
    const onOpenSettings = vi.fn()
    const onLogout = vi.fn()

    render(
      <Sidebar
        user={sampleUser}
        conversations={sampleConversations}
        activeConversationId="c1"
        searchQuery=""
        onSearchChange={vi.fn()}
        onSelectConversation={vi.fn()}
        onNewChat={onNewChat}
        onRenameConversation={vi.fn()}
        onDeleteConversation={vi.fn()}
        onOpenMemory={onOpenMemory}
        onOpenSettings={onOpenSettings}
        onLogout={onLogout}
        memoryCount={3}
        collapsed={false}
        onToggleCollapse={onToggleCollapse}
        mobileOpen={false}
        onCloseMobile={vi.fn()}
      />
    )

    expect(screen.getByAltText('NAGOMI official cherry blossom logo')).toHaveAttribute(
      'src',
      '/assets/nagomi-logo.png'
    )
    expect(screen.getByText('NAGOMI')).toBeInTheDocument()
    expect(screen.getByText('Nemotron Context Design')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Search conversations...')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'New Chat' }))
    expect(onNewChat).toHaveBeenCalledTimes(1)

    await user.click(screen.getByRole('button', { name: 'Collapse sidebar' }))
    expect(onToggleCollapse).toHaveBeenCalledTimes(1)

    await user.click(screen.getByRole('button', { name: 'Log out' }))
    expect(onLogout).toHaveBeenCalledTimes(1)
  })

  it('renders user and AI message controls safely without executing raw HTML', async () => {
    const user = userEvent.setup()
    const onEdit = vi.fn()
    const onRegenerate = vi.fn()
    const onFeedback = vi.fn()

    const userMsg: Message = {
      id: 'm1',
      conversation_id: 'c1',
      role: 'user',
      content: 'Write a hello table.',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      status: 'completed',
      branch_index: 0,
      is_active: true,
      attachments: [],
    }

    const aiMsg: Message = {
      id: 'm2',
      conversation_id: 'c1',
      role: 'assistant',
      content: 'Safe **markdown** output <script>alert("xss")</script>',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      status: 'completed',
      parent_message_id: 'm1',
      branch_index: 0,
      is_active: true,
      total_tokens: 42,
      attachments: [],
    }

    const { container } = render(
      <div>
        <MessageBubble
          message={userMsg}
          onCopy={vi.fn()}
          onEdit={onEdit}
          onDelete={vi.fn()}
          onRegenerate={vi.fn()}
          onRetryError={vi.fn()}
          onFeedback={vi.fn()}
          onSelectBranch={vi.fn()}
          onSaveToMemory={vi.fn()}
        />
        <MessageBubble
          message={aiMsg}
          onCopy={vi.fn()}
          onEdit={vi.fn()}
          onDelete={vi.fn()}
          onRegenerate={onRegenerate}
          onRetryError={vi.fn()}
          onFeedback={onFeedback}
          onSelectBranch={vi.fn()}
          onSaveToMemory={vi.fn()}
        />
      </div>
    )

    // Script tag must NEVER be injected into DOM
    expect(container.querySelector('script')).toBeNull()
    expect(screen.getByText('42 tokens')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Edit message' }))
    const editBox = screen.getByLabelText('Edit message')
    await user.clear(editBox)
    await user.type(editBox, 'Updated question')
    await user.click(screen.getByRole('button', { name: 'Save & Regenerate' }))
    expect(onEdit).toHaveBeenCalledWith('m1', 'Updated question')

    await user.click(screen.getByRole('button', { name: 'Regenerate response' }))
    expect(onRegenerate).toHaveBeenCalledWith('m2')

    await user.click(screen.getByRole('button', { name: 'Thumbs up' }))
    expect(onFeedback).toHaveBeenCalledWith('m2', 'up')
  })

  it('handles composer send and stop-streaming states', async () => {
    const user = userEvent.setup()
    const onSend = vi.fn()
    const onStop = vi.fn()

    const { rerender } = render(
      <ChatComposer
        value="Hello Nemotron"
        onChange={vi.fn()}
        onSend={onSend}
        onStopStreaming={onStop}
        onFilesSelected={vi.fn()}
        onRemoveAttachment={vi.fn()}
        attachments={[]}
        pendingUploads={[]}
        uploadError={null}
        isStreaming={false}
      />
    )

    await user.click(screen.getByRole('button', { name: 'Send message' }))
    expect(onSend).toHaveBeenCalledTimes(1)

    rerender(
      <ChatComposer
        value=""
        onChange={vi.fn()}
        onSend={onSend}
        onStopStreaming={onStop}
        onFilesSelected={vi.fn()}
        onRemoveAttachment={vi.fn()}
        attachments={[]}
        pendingUploads={[]}
        uploadError={null}
        isStreaming={true}
      />
    )

    await user.click(screen.getByRole('button', { name: 'Stop generating' }))
    expect(onStop).toHaveBeenCalledTimes(1)
  })

  it('supports responsive mobile sidebar drawer and memory approval workflow', async () => {
    const user = userEvent.setup()
    const onCloseMobile = vi.fn()
    const onUpdateMemory = vi.fn().mockResolvedValue(undefined)

    const sampleMemories: Memory[] = [
      {
        id: 'mem-1',
        memory_content: 'Prefer Rust or Python examples.',
        memory_category: 'technical',
        approved: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]

    render(
      <div>
        <Sidebar
          user={sampleUser}
          conversations={sampleConversations}
          activeConversationId="c1"
          searchQuery=""
          onSearchChange={vi.fn()}
          onSelectConversation={vi.fn()}
          onNewChat={vi.fn()}
          onRenameConversation={vi.fn()}
          onDeleteConversation={vi.fn()}
          onOpenMemory={vi.fn()}
          onOpenSettings={vi.fn()}
          onLogout={vi.fn()}
          memoryCount={0}
          collapsed={false}
          onToggleCollapse={vi.fn()}
          mobileOpen={true}
          onCloseMobile={onCloseMobile}
        />
        <MemoryDialog
          open={true}
          onOpenChange={vi.fn()}
          memories={sampleMemories}
          onCreateMemory={vi.fn().mockResolvedValue(undefined)}
          onUpdateMemory={onUpdateMemory}
          onDeleteMemory={vi.fn().mockResolvedValue(undefined)}
        />
      </div>
    )

    expect(screen.getByText('Awaiting Your Approval (1)')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Approve' }))
    expect(onUpdateMemory).toHaveBeenCalledWith('mem-1', { approved: true })
  })
})
