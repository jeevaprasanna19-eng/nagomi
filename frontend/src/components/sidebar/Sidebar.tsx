import { useState } from 'react'
import {
  Brain,
  Check,
  LogOut,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  Plus,
  Search,
  Settings,
  Trash2,
  X,
} from 'lucide-react'
import { NagomiLogo } from '@/components/ui/nagomi-logo'
import { Button } from '@/components/ui/button'
import type { Conversation, User } from '@/types'

interface SidebarProps {
  user: User
  conversations: Conversation[]
  activeConversationId: string | null
  searchQuery: string
  onSearchChange: (q: string) => void
  onSelectConversation: (id: string) => void
  onNewChat: () => void
  onRenameConversation: (id: string, title: string) => void
  onDeleteConversation: (id: string) => void
  onOpenMemory: () => void
  onOpenSettings: () => void
  onLogout: () => void
  memoryCount: number
  collapsed: boolean
  onToggleCollapse: () => void
  mobileOpen: boolean
  onCloseMobile: () => void
}

function groupConversationsByRecency(conversations: Conversation[]) {
  const now = new Date()
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const sevenDaysAgo = todayStart - 6 * 24 * 60 * 60 * 1000

  const recent: Conversation[] = []
  const previous7Days: Conversation[] = []
  const older: Conversation[] = []

  for (const conv of conversations) {
    const updated = new Date(conv.updated_at).getTime()
    if (updated >= todayStart) {
      recent.push(conv)
    } else if (updated >= sevenDaysAgo) {
      previous7Days.push(conv)
    } else {
      older.push(conv)
    }
  }

  return [
    { label: 'Recent Conversations', items: recent },
    { label: 'Previous 7 Days', items: previous7Days },
    { label: 'Conversation History', items: older },
  ].filter((g) => g.items.length > 0)
}

export function Sidebar({
  user,
  conversations,
  activeConversationId,
  searchQuery,
  onSearchChange,
  onSelectConversation,
  onNewChat,
  onRenameConversation,
  onDeleteConversation,
  onOpenMemory,
  onOpenSettings,
  onLogout,
  memoryCount,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const [editingId, setEditingId] = useState<string | null>(null)
  const [draftTitle, setDraftTitle] = useState('')

  const groups = groupConversationsByRecency(conversations)

  const handleConfirmRename = (id: string) => {
    const trimmed = draftTitle.trim()
    if (trimmed) {
      onRenameConversation(id, trimmed)
    }
    setEditingId(null)
  }

  const sidebarContent = (isCompact: boolean) => (
    <aside
      aria-label="NAGOMI Navigation Sidebar"
      className={`flex h-full flex-col bg-[#593A2B] text-[#FFFCF7] transition-all duration-200 ${
        isCompact ? 'w-[72px]' : 'w-72'
      }`}
    >
      {/* Top brand bar */}
      <div className="flex items-center justify-between border-b border-[#FFFCF7]/12 px-3.5 py-3.5">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <NagomiLogo size="sm" variant="light" />
          {!isCompact && (
            <div className="min-w-0">
              <span className="block truncate text-base font-semibold tracking-wide text-[#FFFCF7]">
                NAGOMI
              </span>
              <span className="block truncate text-[10px] tracking-wider text-[#F5EBDD]/75 uppercase">
                Nemotron 3 Ultra
              </span>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={mobileOpen ? onCloseMobile : onToggleCollapse}
          aria-label={isCompact ? 'Expand sidebar' : 'Collapse sidebar'}
          title={isCompact ? 'Expand sidebar' : 'Collapse sidebar'}
          className="rounded-lg p-1.5 text-[#F5EBDD]/80 hover:bg-[#FFFCF7]/10 hover:text-[#FFFCF7]"
        >
          {mobileOpen ? (
            <X className="h-4 w-4" />
          ) : isCompact ? (
            <PanelLeftOpen className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
        </button>
      </div>

      {/* New Chat & Search */}
      <div className="space-y-2.5 p-3">
        <Button
          type="button"
          onClick={() => {
            onNewChat()
            onCloseMobile()
          }}
          className={`w-full bg-[#722F37] text-[#FFFCF7] hover:bg-[#5E252C] ${
            isCompact ? 'px-0 justify-center' : 'justify-start'
          }`}
          title="New Chat"
        >
          <Plus className="h-4 w-4 shrink-0" />
          {!isCompact && <span>New Chat</span>}
        </Button>

        {!isCompact && (
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#F5EBDD]/60" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search conversations..."
              aria-label="Search conversations"
              className="h-9 w-full rounded-lg border border-[#FFFCF7]/15 bg-[#30251F]/40 pl-8 pr-3 text-xs text-[#FFFCF7] placeholder:text-[#F5EBDD]/55 focus:border-[#F5EBDD]/40 focus:outline-none"
            />
          </div>
        )}
      </div>

      {/* Conversation list */}
      <div className="flex-1 overflow-y-auto px-2.5 py-1">
        {isCompact ? (
          <div className="flex flex-col items-center gap-1.5">
            {conversations.slice(0, 10).map((conv) => {
              const active = conv.id === activeConversationId
              return (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => onSelectConversation(conv.id)}
                  title={conv.title}
                  className={`flex h-9 w-9 items-center justify-center rounded-lg transition-colors ${
                    active
                      ? 'bg-[#722F37] text-[#FFFCF7]'
                      : 'text-[#F5EBDD]/75 hover:bg-[#FFFCF7]/10'
                  }`}
                >
                  <MessageSquare className="h-4 w-4" />
                </button>
              )
            })}
          </div>
        ) : groups.length === 0 ? (
          <div className="px-2 py-8 text-center text-xs text-[#F5EBDD]/60">
            {searchQuery
              ? 'No conversations match your search.'
              : 'No conversations yet. Start a new chat above.'}
          </div>
        ) : (
          <div className="space-y-4">
            {groups.map((group) => (
              <div key={group.label}>
                <p className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-wider text-[#F5EBDD]/60">
                  {group.label}
                </p>
                <div className="space-y-0.5">
                  {group.items.map((conv) => {
                    const active = conv.id === activeConversationId
                    const isEditing = editingId === conv.id
                    return (
                      <div
                        key={conv.id}
                        className={`group flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm transition-colors ${
                          active
                            ? 'bg-[#722F37] text-[#FFFCF7]'
                            : 'text-[#F5EBDD]/90 hover:bg-[#FFFCF7]/10'
                        }`}
                      >
                        {isEditing ? (
                          <div className="flex flex-1 items-center gap-1">
                            <input
                              type="text"
                              value={draftTitle}
                              onChange={(e) => setDraftTitle(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter') handleConfirmRename(conv.id)
                                if (e.key === 'Escape') setEditingId(null)
                              }}
                              autoFocus
                              aria-label="Rename conversation"
                              className="h-7 flex-1 rounded bg-[#FFFCF7] px-2 text-xs text-[#30251F] focus:outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => handleConfirmRename(conv.id)}
                              aria-label="Save title"
                              className="rounded p-1 hover:bg-[#FFFCF7]/15"
                            >
                              <Check className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ) : (
                          <>
                            <button
                              type="button"
                              onClick={() => {
                                onSelectConversation(conv.id)
                                onCloseMobile()
                              }}
                              className="flex min-w-0 flex-1 items-center gap-2 text-left"
                            >
                              <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-80" />
                              <span className="truncate text-xs font-medium">{conv.title}</span>
                            </button>
                            <div className="flex shrink-0 items-center opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  setEditingId(conv.id)
                                  setDraftTitle(conv.title)
                                }}
                                aria-label={`Rename ${conv.title}`}
                                className="rounded p-1 hover:bg-[#FFFCF7]/15"
                              >
                                <Pencil className="h-3 w-3" />
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  onDeleteConversation(conv.id)
                                }}
                                aria-label={`Delete ${conv.title}`}
                                className="rounded p-1 hover:bg-[#FFFCF7]/15"
                              >
                                <Trash2 className="h-3 w-3" />
                              </button>
                            </div>
                          </>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Bottom utilities: Memory, Settings, User Profile, Logout */}
      <div className="border-t border-[#FFFCF7]/12 p-2.5 space-y-1">
        <button
          type="button"
          onClick={() => {
            onOpenMemory()
            onCloseMobile()
          }}
          title="Memory"
          className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium text-[#F5EBDD] hover:bg-[#FFFCF7]/10 ${
            isCompact ? 'justify-center px-0' : 'justify-between'
          }`}
        >
          <span className="flex items-center gap-2.5">
            <Brain className="h-4 w-4 shrink-0" />
            {!isCompact && <span>Memories</span>}
          </span>
          {!isCompact && (
            <span className="rounded-full bg-[#722F37] px-2 py-0.5 text-[10px] font-semibold text-[#FFFCF7]">
              {memoryCount}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => {
            onOpenSettings()
            onCloseMobile()
          }}
          title="Settings"
          className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium text-[#F5EBDD] hover:bg-[#FFFCF7]/10 ${
            isCompact ? 'justify-center px-0' : ''
          }`}
        >
          <Settings className="h-4 w-4 shrink-0" />
          {!isCompact && <span>Settings</span>}
        </button>

        <div
          className={`mt-2 flex items-center gap-2.5 rounded-xl bg-[#30251F]/35 px-2.5 py-2 ${
            isCompact ? 'justify-center px-1' : 'justify-between'
          }`}
        >
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#722F37] text-xs font-semibold text-[#FFFCF7]">
              {user.full_name.charAt(0).toUpperCase()}
            </div>
            {!isCompact && (
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-[#FFFCF7]">
                  {user.full_name}
                </p>
                <p className="truncate text-[10px] text-[#F5EBDD]/70">{user.email}</p>
              </div>
            )}
          </div>
          {!isCompact && (
            <button
              type="button"
              onClick={onLogout}
              aria-label="Log out"
              title="Log out"
              className="rounded-lg p-1.5 text-[#F5EBDD]/80 hover:bg-[#722F37] hover:text-[#FFFCF7]"
            >
              <LogOut className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
    </aside>
  )

  return (
    <>
      {/* Desktop persistent collapsible sidebar */}
      <div className="hidden h-full md:block">{sidebarContent(collapsed)}</div>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div
            className="fixed inset-0 bg-[#30251F]/50"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative z-50 h-full">{sidebarContent(false)}</div>
        </div>
      )}
    </>
  )
}
