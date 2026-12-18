import React, { useEffect, useState } from 'react'
import { Check, Pencil, Plus, Search, ShieldCheck, Trash2, X } from 'lucide-react'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import type { Memory, MemoryCategory } from '@/types'

interface MemoryDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  memories: Memory[]
  initialDraftContent?: string
  onCreateMemory: (payload: {
    memory_content: string
    memory_category: MemoryCategory
    approved: boolean
  }) => Promise<void>
  onUpdateMemory: (
    id: string,
    payload: { memory_content?: string; memory_category?: MemoryCategory; approved?: boolean }
  ) => Promise<void>
  onDeleteMemory: (id: string) => Promise<void>
}

const CATEGORIES: MemoryCategory[] = [
  'general',
  'language',
  'style',
  'project',
  'technical',
  'instruction',
]

export function MemoryDialog({
  open,
  onOpenChange,
  memories,
  initialDraftContent = '',
  onCreateMemory,
  onUpdateMemory,
  onDeleteMemory,
}: MemoryDialogProps) {
  const [search, setSearch] = useState('')
  const [newContent, setNewContent] = useState(initialDraftContent)
  const [newCategory, setNewCategory] = useState<MemoryCategory>('general')
  const [saving, setSaving] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editContent, setEditContent] = useState('')
  const [editCategory, setEditCategory] = useState<MemoryCategory>('general')

  useEffect(() => {
    if (initialDraftContent) {
      setNewContent(initialDraftContent)
    }
  }, [initialDraftContent, open])

  const filtered = memories.filter((m) => {
    const q = search.trim().toLowerCase()
    if (!q) return true
    return (
      m.memory_content.toLowerCase().includes(q) ||
      m.memory_category.toLowerCase().includes(q)
    )
  })

  const pendingMemories = filtered.filter((m) => !m.approved)
  const approvedMemories = filtered.filter((m) => m.approved)

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    if (newContent.trim().length < 2) return
    setSaving(true)
    try {
      await onCreateMemory({
        memory_content: newContent.trim(),
        memory_category: newCategory,
        approved: true,
      })
      setNewContent('')
    } finally {
      setSaving(false)
    }
  }

  const handleSaveEdit = async (id: string) => {
    if (editContent.trim().length < 2) return
    await onUpdateMemory(id, {
      memory_content: editContent.trim(),
      memory_category: editCategory,
    })
    setEditingId(null)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[86vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-[#722F37]" />
            Personal Memory &amp; Preferences
          </DialogTitle>
          <DialogDescription>
            NAGOMI only uses memories that you explicitly approve. Edit, approve, or delete memories anytime.
          </DialogDescription>
        </DialogHeader>

        {/* Add / approve new memory form */}
        <form onSubmit={handleAdd} className="space-y-3 rounded-xl bg-[#F5EBDD] p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#593A2B]">
            Add &amp; Approve New Memory
          </p>
          <textarea
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
            rows={2}
            placeholder="e.g., Always explain architecture trade-offs concisely and use Python type hints."
            className="w-full rounded-lg border border-[#593A2B]/25 bg-[#FFFCF7] p-2.5 text-sm text-[#30251F] placeholder:text-[#30251F]/45 focus:outline-none focus:ring-2 focus:ring-[#722F37]"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value as MemoryCategory)}
              aria-label="Memory category"
              className="h-9 rounded-lg border border-[#593A2B]/25 bg-[#FFFCF7] px-3 text-xs font-medium text-[#30251F] focus:outline-none focus:ring-2 focus:ring-[#722F37]"
            >
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  Category: {cat}
                </option>
              ))}
            </select>
            <Button type="submit" size="sm" disabled={saving || newContent.trim().length < 2}>
              <Plus className="h-3.5 w-3.5" />
              Approve &amp; Save Memory
            </Button>
          </div>
        </form>

        {/* Search */}
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#593A2B]/60" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search saved memories..."
            className="pl-9"
          />
        </div>

        {/* Pending Approval Section */}
        {pendingMemories.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#722F37]">
              Awaiting Your Approval ({pendingMemories.length})
            </p>
            {pendingMemories.map((mem) => (
              <div
                key={mem.id}
                className="flex items-start justify-between gap-3 rounded-xl border border-[#722F37]/30 bg-[#722F37]/5 p-3"
              >
                <div className="space-y-1">
                  <Badge variant="accent">{mem.memory_category}</Badge>
                  <p className="text-sm text-[#30251F]">{mem.memory_content}</p>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Button
                    type="button"
                    size="sm"
                    variant="accent"
                    onClick={() => onUpdateMemory(mem.id, { approved: true })}
                  >
                    <Check className="h-3.5 w-3.5" />
                    Approve
                  </Button>
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    onClick={() => onDeleteMemory(mem.id)}
                    aria-label="Discard memory"
                  >
                    <Trash2 className="h-4 w-4 text-[#722F37]" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Approved Memories */}
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#593A2B]">
            Active Approved Memories ({approvedMemories.length})
          </p>
          {approvedMemories.length === 0 ? (
            <p className="rounded-xl border border-dashed border-[#593A2B]/25 p-5 text-center text-sm text-[#30251F]/60">
              No memories stored yet. Add preferences above or save insights directly from chat messages.
            </p>
          ) : (
            <div className="space-y-2">
              {approvedMemories.map((mem) => (
                <div
                  key={mem.id}
                  className="rounded-xl border border-[#593A2B]/15 bg-[#FFFCF7] p-3 shadow-soft"
                >
                  {editingId === mem.id ? (
                    <div className="space-y-2">
                      <textarea
                        value={editContent}
                        onChange={(e) => setEditContent(e.target.value)}
                        rows={2}
                        className="w-full rounded-lg border border-[#593A2B]/25 bg-[#FFFCF7] p-2 text-sm text-[#30251F]"
                      />
                      <div className="flex items-center justify-between gap-2">
                        <select
                          value={editCategory}
                          onChange={(e) =>
                            setEditCategory(e.target.value as MemoryCategory)
                          }
                          className="h-8 rounded-lg border border-[#593A2B]/25 bg-[#FFFCF7] px-2 text-xs"
                        >
                          {CATEGORIES.map((c) => (
                            <option key={c} value={c}>
                              {c}
                            </option>
                          ))}
                        </select>
                        <div className="flex gap-1.5">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => setEditingId(null)}
                          >
                            <X className="h-3.5 w-3.5" />
                            Cancel
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            onClick={() => handleSaveEdit(mem.id)}
                          >
                            Save
                          </Button>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1">
                        <Badge variant="secondary">{mem.memory_category}</Badge>
                        <p className="text-sm text-[#30251F]">{mem.memory_content}</p>
                      </div>
                      <div className="flex shrink-0 items-center gap-1">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(mem.id)
                            setEditContent(mem.memory_content)
                            setEditCategory(mem.memory_category)
                          }}
                          aria-label="Edit memory"
                          className="rounded-lg p-1.5 text-[#593A2B]/70 hover:bg-[#F5EBDD] hover:text-[#30251F]"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onDeleteMemory(mem.id)}
                          aria-label="Delete memory"
                          className="rounded-lg p-1.5 text-[#593A2B]/70 hover:bg-[#F5EBDD] hover:text-[#722F37]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
