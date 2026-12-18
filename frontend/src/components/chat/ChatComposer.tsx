import React, { useRef, useState } from 'react'
import {
  FileText,
  Image as ImageIcon,
  Loader2,
  Paperclip,
  Send,
  Square,
  X,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import type { UploadedFile } from '@/types'

interface PendingUpload {
  tempId: string
  name: string
  progress: number
}

interface ChatComposerProps {
  value: string
  onChange: (value: string) => void
  onSend: () => void
  onStopStreaming: () => void
  onFilesSelected: (files: FileList | File[]) => void
  onRemoveAttachment: (fileId: string) => void
  onPreviewFile?: (fileId: string) => void
  attachments: UploadedFile[]
  pendingUploads: PendingUpload[]
  uploadError: string | null
  isStreaming: boolean
  disabled?: boolean
}

export function ChatComposer({
  value,
  onChange,
  onSend,
  onStopStreaming,
  onFilesSelected,
  onRemoveAttachment,
  onPreviewFile,
  attachments,
  pendingUploads,
  uploadError,
  isStreaming,
  disabled = false,
}: ChatComposerProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)
  const [isDragging, setIsDragging] = useState(false)

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (!isStreaming && (value.trim() || attachments.length > 0)) {
        onSend()
      }
    }
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      onFilesSelected(e.dataTransfer.files)
    }
  }

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault()
        setIsDragging(true)
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={handleDrop}
      className={`mx-auto w-full max-w-4xl rounded-2xl border bg-[#FFFCF7] p-3 shadow-card transition-colors ${
        isDragging ? 'border-[#722F37] ring-2 ring-[#722F37]/25' : 'border-[#593A2B]/20'
      }`}
    >
      {/* Attachment & upload status bar */}
      {(attachments.length > 0 || pendingUploads.length > 0 || uploadError) && (
        <div className="mb-2.5 space-y-2 border-b border-[#593A2B]/10 pb-2.5">
          {uploadError && (
            <p className="text-xs font-medium text-[#722F37]" role="alert">
              {uploadError}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            {pendingUploads.map((item) => (
              <div
                key={item.tempId}
                className="flex items-center gap-2 rounded-xl border border-[#593A2B]/20 bg-[#F5EBDD] px-2.5 py-1.5 text-xs text-[#30251F]"
              >
                <Loader2 className="h-3.5 w-3.5 animate-spin text-[#722F37]" />
                <span className="max-w-[160px] truncate">{item.name}</span>
                <span className="font-semibold text-[#722F37]">{item.progress}%</span>
              </div>
            ))}

            {attachments.map((file) => {
              const isImg = ['.png', '.jpg', '.jpeg'].includes(file.file_ext.toLowerCase())
              return (
                <div
                  key={file.id}
                  className="flex items-center gap-2 rounded-xl border border-[#593A2B]/20 bg-[#F5EBDD] px-2.5 py-1.5 text-xs text-[#30251F]"
                >
                  {isImg ? (
                    <ImageIcon className="h-3.5 w-3.5 text-[#722F37]" />
                  ) : (
                    <FileText className="h-3.5 w-3.5 text-[#593A2B]" />
                  )}
                  <button
                    type="button"
                    onClick={() => onPreviewFile?.(file.id)}
                    className="max-w-[180px] text-left hover:underline"
                  >
                    <p className="truncate font-medium">{file.original_filename}</p>
                    <p className="text-[10px] text-[#30251F]/65">
                      {formatSize(file.size_bytes)} · {file.chunk_count > 0 ? `${file.chunk_count} chunks` : file.extraction_status}
                    </p>
                  </button>
                  <button
                    type="button"
                    onClick={() => onRemoveAttachment(file.id)}
                    aria-label={`Remove ${file.original_filename}`}
                    className="rounded p-0.5 text-[#30251F]/60 hover:bg-[#593A2B]/10 hover:text-[#722F37]"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {isDragging && (
        <div className="mb-2 rounded-xl border border-dashed border-[#722F37] bg-[#F5EBDD]/60 py-2 text-center text-xs font-medium text-[#722F37]">
          Drop PDF, TXT, DOCX, or PNG/JPG files to attach
        </div>
      )}

      <div className="flex items-end gap-2">
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.txt,.docx,.png,.jpg,.jpeg"
          className="hidden"
          onChange={(e) => {
            if (e.target.files && e.target.files.length > 0) {
              onFilesSelected(e.target.files)
              e.target.value = ''
            }
          }}
        />
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={() => fileInputRef.current?.click()}
          disabled={disabled || isStreaming}
          aria-label="Attach document or image"
          title="Attach PDF, TXT, DOCX, PNG, or JPG"
          className="shrink-0 text-[#593A2B] hover:bg-[#F5EBDD]"
        >
          <Paperclip className="h-5 w-5" />
        </Button>

        <textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => {
            onChange(e.target.value)
            e.target.style.height = 'auto'
            e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px`
          }}
          onKeyDown={handleKeyDown}
          rows={1}
          disabled={disabled}
          placeholder="Message NAGOMI... (Shift+Enter for new line, or drop files here)"
          aria-label="Message input"
          className="max-h-[180px] min-h-[40px] flex-1 resize-none bg-transparent py-2 text-sm text-[#30251F] placeholder:text-[#30251F]/45 focus:outline-none sm:text-[15px]"
        />

        {isStreaming ? (
          <Button
            type="button"
            variant="accent"
            size="icon"
            onClick={onStopStreaming}
            aria-label="Stop generating"
            title="Stop generating"
            className="shrink-0"
          >
            <Square className="h-4 w-4 fill-current" />
          </Button>
        ) : (
          <Button
            type="button"
            onClick={onSend}
            disabled={disabled || (!value.trim() && attachments.length === 0) || pendingUploads.length > 0}
            aria-label="Send message"
            title="Send message"
            className="shrink-0"
          >
            <Send className="h-4 w-4" />
            <span className="hidden sm:inline">Send</span>
          </Button>
        )}
      </div>
    </div>
  )
}
