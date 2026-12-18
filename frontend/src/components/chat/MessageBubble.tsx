import { useState } from 'react'
import {
  AlertTriangle,
  BookmarkPlus,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Copy,
  FileText,
  Image as ImageIcon,
  Pencil,
  RefreshCw,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  X,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { MarkdownRenderer } from '@/components/chat/MarkdownRenderer'
import type { Message } from '@/types'

interface MessageBubbleProps {
  message: Message
  siblings?: Message[]
  isStreamingThis?: boolean
  onCopy: (content: string) => void
  onEdit: (messageId: string, newContent: string) => void
  onDelete: (messageId: string) => void
  onRegenerate: (messageId: string) => void
  onRetryError: (message: Message) => void
  onFeedback: (messageId: string, feedback: 'up' | 'down' | null) => void
  onSelectBranch: (messageId: string) => void
  onSaveToMemory: (content: string) => void
  onPreviewFile?: (fileId: string) => void
}

export function MessageBubble({
  message,
  siblings = [],
  isStreamingThis = false,
  onCopy,
  onEdit,
  onDelete,
  onRegenerate,
  onRetryError,
  onFeedback,
  onSelectBranch,
  onSaveToMemory,
  onPreviewFile,
}: MessageBubbleProps) {
  const [copied, setCopied] = useState(false)
  const [editing, setEditing] = useState(false)
  const [draftContent, setDraftContent] = useState(message.content)
  const [showReasoning, setShowReasoning] = useState(false)

  const isUser = message.role === 'user'
  const sortedSiblings = [...siblings].sort((a, b) => a.branch_index - b.branch_index)
  const currentSiblingIdx = sortedSiblings.findIndex((s) => s.id === message.id)

  const handleCopyClick = () => {
    onCopy(message.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 1600)
  }

  const handleSaveEdit = () => {
    const trimmed = draftContent.trim()
    if (!trimmed) return
    setEditing(false)
    onEdit(message.id, trimmed)
  }

  return (
    <div
      className={`group flex w-full flex-col gap-1.5 ${
        isUser ? 'items-end' : 'items-start'
      }`}
    >
      <div
        className={`relative max-w-[92%] rounded-2xl px-4 py-3 sm:max-w-[82%] ${
          isUser
            ? 'bg-[#593A2B] text-[#FFFCF7] shadow-soft'
            : 'border border-[#593A2B]/15 bg-[#FFFCF7] text-[#30251F] shadow-soft'
        }`}
      >
        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <span
            className={`font-semibold tracking-wide ${
              isUser ? 'text-[#F5EBDD]' : 'text-[#593A2B]'
            }`}
          >
            {isUser ? 'You' : 'NAGOMI'}
          </span>

          <div className="flex items-center gap-1.5">
            {!isUser && message.status === 'streaming' && (
              <Badge variant="accent" className="px-2 py-0 text-[10px]">
                Streaming...
              </Badge>
            )}
            {!isUser && message.status === 'cancelled' && (
              <Badge variant="secondary" className="px-2 py-0 text-[10px]">
                Stopped
              </Badge>
            )}
            {!isUser && message.status === 'error' && (
              <Badge variant="accent" className="px-2 py-0 text-[10px]">
                Error
              </Badge>
            )}
            {!isUser && message.total_tokens != null && message.status === 'completed' && (
              <span className="text-[10px] text-[#30251F]/55">
                {message.total_tokens} tokens
              </span>
            )}
          </div>
        </div>

        {/* Attachments attached to this message */}
        {message.attachments && message.attachments.length > 0 && (
          <div className="mb-2.5 flex flex-wrap gap-1.5">
            {message.attachments.map((att) => {
              const isImg = ['.png', '.jpg', '.jpeg'].includes(att.file_ext.toLowerCase())
              return (
                <button
                  key={att.id}
                  type="button"
                  onClick={() => onPreviewFile?.(att.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs transition-opacity hover:opacity-90 ${
                    isUser
                      ? 'bg-[#FFFCF7]/15 text-[#FFFCF7]'
                      : 'border border-[#593A2B]/20 bg-[#F5EBDD] text-[#30251F]'
                  }`}
                >
                  {isImg ? (
                    <ImageIcon className="h-3.5 w-3.5 shrink-0" />
                  ) : (
                    <FileText className="h-3.5 w-3.5 shrink-0" />
                  )}
                  <span className="max-w-[180px] truncate font-medium">
                    {att.original_filename}
                  </span>
                </button>
              )
            })}
          </div>
        )}

        {/* Optional reasoning trace from Nemotron 3 Ultra */}
        {!isUser && message.reasoning_content && (
          <div className="mb-3 rounded-xl border border-[#593A2B]/15 bg-[#F5EBDD]/60 px-3 py-2">
            <button
              type="button"
              onClick={() => setShowReasoning((prev) => !prev)}
              className="flex w-full items-center justify-between text-xs font-medium text-[#593A2B]"
            >
              <span>Model reasoning trace</span>
              <ChevronDown
                className={`h-3.5 w-3.5 transition-transform ${
                  showReasoning ? 'rotate-180' : ''
                }`}
              />
            </button>
            {showReasoning && (
              <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-[#30251F]/80">
                {message.reasoning_content}
              </p>
            )}
          </div>
        )}

        {/* Message content or inline edit box */}
        {editing ? (
          <div className="space-y-2">
            <textarea
              value={draftContent}
              onChange={(e) => setDraftContent(e.target.value)}
              rows={3}
              aria-label="Edit message"
              className="w-full min-w-[240px] rounded-lg border border-[#F5EBDD]/40 bg-[#FFFCF7] p-2.5 text-sm text-[#30251F] focus:outline-none focus:ring-2 focus:ring-[#722F37]"
            />
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  setEditing(false)
                  setDraftContent(message.content)
                }}
              >
                <X className="h-3.5 w-3.5" />
                Cancel
              </Button>
              <Button type="button" size="sm" variant="accent" onClick={handleSaveEdit}>
                Save & Regenerate
              </Button>
            </div>
          </div>
        ) : isUser ? (
          <p className="whitespace-pre-wrap text-sm leading-relaxed sm:text-[15px]">
            {message.content}
          </p>
        ) : message.status === 'error' ? (
          <div className="space-y-2.5">
            {message.content && <MarkdownRenderer content={message.content} />}
            <div className="flex items-start gap-2 rounded-xl border border-[#722F37]/30 bg-[#722F37]/10 p-3 text-xs text-[#722F37]">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <div className="space-y-1.5">
                <p className="font-medium">
                  {message.error_message || 'NVIDIA Nemotron 3 Ultra request failed.'}
                </p>
                <Button
                  type="button"
                  size="sm"
                  variant="accent"
                  onClick={() => onRetryError(message)}
                  className="h-7 px-2.5 text-xs"
                >
                  <RefreshCw className="h-3 w-3" />
                  Retry response
                </Button>
              </div>
            </div>
          </div>
        ) : (
          <div>
            {message.content ? (
              <MarkdownRenderer content={message.content} />
            ) : isStreamingThis ? (
              <div className="flex items-center gap-1.5 py-1 text-xs text-[#593A2B]">
                <span className="h-2 w-2 animate-pulse rounded-full bg-[#722F37]" />
                <span>Thinking with Nemotron 3 Ultra...</span>
              </div>
            ) : null}
          </div>
        )}
      </div>

      {/* Controls row */}
      {!editing && (
        <div className="flex flex-wrap items-center gap-1 px-1 text-xs text-[#30251F]/65">
          {!isUser && sortedSiblings.length > 1 && currentSiblingIdx !== -1 && (
            <div className="mr-1.5 flex items-center gap-0.5 rounded-lg border border-[#593A2B]/20 bg-[#FFFCF7] px-1 py-0.5">
              <button
                type="button"
                aria-label="Previous response branch"
                disabled={currentSiblingIdx === 0}
                onClick={() => onSelectBranch(sortedSiblings[currentSiblingIdx - 1].id)}
                className="rounded p-0.5 hover:bg-[#F5EBDD] disabled:opacity-35"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </button>
              <span className="px-1 text-[11px] font-medium">
                {currentSiblingIdx + 1}/{sortedSiblings.length}
              </span>
              <button
                type="button"
                aria-label="Next response branch"
                disabled={currentSiblingIdx === sortedSiblings.length - 1}
                onClick={() => onSelectBranch(sortedSiblings[currentSiblingIdx + 1].id)}
                className="rounded p-0.5 hover:bg-[#F5EBDD] disabled:opacity-35"
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={handleCopyClick}
            aria-label={isUser ? 'Copy message' : 'Copy response'}
            title={isUser ? 'Copy message' : 'Copy response'}
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-[#FFFCF7] hover:text-[#30251F]"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-[#722F37]" /> : <Copy className="h-3.5 w-3.5" />}
            <span className="hidden sm:inline">{copied ? 'Copied' : 'Copy'}</span>
          </button>

          {isUser ? (
            <>
              <button
                type="button"
                onClick={() => {
                  setDraftContent(message.content)
                  setEditing(true)
                }}
                aria-label="Edit message"
                title="Edit message"
                className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-[#FFFCF7] hover:text-[#30251F]"
              >
                <Pencil className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Edit</span>
              </button>
              <button
                type="button"
                onClick={() => onDelete(message.id)}
                aria-label="Delete message"
                title="Delete message"
                className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-[#FFFCF7] hover:text-[#722F37]"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Delete</span>
              </button>
              <button
                type="button"
                onClick={() => onSaveToMemory(message.content)}
                aria-label="Save to memory"
                title="Save useful preference to memory"
                className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-[#FFFCF7] hover:text-[#722F37]"
              >
                <BookmarkPlus className="h-3.5 w-3.5" />
              </button>
            </>
          ) : (
            !isStreamingThis && (
              <>
                <button
                  type="button"
                  onClick={() => onRegenerate(message.id)}
                  aria-label="Regenerate response"
                  title="Regenerate response"
                  className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-[#FFFCF7] hover:text-[#30251F]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Regenerate</span>
                </button>
                <button
                  type="button"
                  onClick={() =>
                    onFeedback(message.id, message.feedback === 'up' ? null : 'up')
                  }
                  aria-label="Thumbs up"
                  title="Helpful response"
                  className={`rounded-md p-1 hover:bg-[#FFFCF7] ${
                    message.feedback === 'up' ? 'text-[#722F37]' : ''
                  }`}
                >
                  <ThumbsUp className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() =>
                    onFeedback(message.id, message.feedback === 'down' ? null : 'down')
                  }
                  aria-label="Thumbs down"
                  title="Unhelpful response"
                  className={`rounded-md p-1 hover:bg-[#FFFCF7] ${
                    message.feedback === 'down' ? 'text-[#722F37]' : ''
                  }`}
                >
                  <ThumbsDown className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => onSaveToMemory(message.content.slice(0, 400))}
                  aria-label="Save insight to memory"
                  title="Approve & save to memory"
                  className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-[#FFFCF7] hover:text-[#722F37]"
                >
                  <BookmarkPlus className="h-3.5 w-3.5" />
                </button>
              </>
            )
          )}
        </div>
      )}
    </div>
  )
}
