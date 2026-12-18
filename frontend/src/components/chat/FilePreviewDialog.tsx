import { useEffect, useState } from 'react'
import { FileText, Image as ImageIcon, Loader2 } from 'lucide-react'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Badge } from '@/components/ui/badge'
import { fileApi } from '@/services/api'
import type { UploadedFile } from '@/types'

interface FilePreviewDialogProps {
  fileId: string | null
  onOpenChange: (open: boolean) => void
}

export function FilePreviewDialog({ fileId, onOpenChange }: FilePreviewDialogProps) {
  const [meta, setMeta] = useState<UploadedFile | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!fileId) {
      setMeta(null)
      return
    }
    setLoading(true)
    setError(null)
    fileApi
      .get(fileId)
      .then((res) => setMeta(res))
      .catch(() => setError('Unable to load file preview.'))
      .finally(() => setLoading(false))
  }, [fileId])

  const isImage =
    meta && ['.png', '.jpg', '.jpeg'].includes(meta.file_ext.toLowerCase())

  return (
    <Dialog open={Boolean(fileId)} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[84vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            {isImage ? (
              <ImageIcon className="h-5 w-5 text-[#722F37]" />
            ) : (
              <FileText className="h-5 w-5 text-[#593A2B]" />
            )}
            <span className="truncate">{meta?.original_filename ?? 'File Preview'}</span>
          </DialogTitle>
          <DialogDescription>
            {meta
              ? `${meta.file_ext.toUpperCase()} · ${(meta.size_bytes / 1024).toFixed(1)} KB · ${meta.chunk_count} indexed chunks`
              : 'Inspecting attached file metadata and preview.'}
          </DialogDescription>
        </DialogHeader>

        {loading && (
          <div className="flex items-center justify-center py-10 text-sm text-[#593A2B]">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-[#722F37]" />
            Loading preview...
          </div>
        )}

        {error && (
          <p className="rounded-xl bg-[#722F37]/10 p-3 text-sm text-[#722F37]">{error}</p>
        )}

        {meta && !loading && (
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Badge variant="secondary">Status: {meta.extraction_status}</Badge>
              <Badge variant="outline">{meta.content_type}</Badge>
            </div>

            {isImage ? (
              <div className="overflow-hidden rounded-xl border border-[#593A2B]/20 bg-[#F5EBDD] p-2">
                <img
                  src={fileApi.contentUrl(meta.id)}
                  alt={meta.original_filename}
                  className="mx-auto max-h-[420px] w-auto rounded-lg object-contain"
                />
              </div>
            ) : meta.extracted_preview ? (
              <div className="rounded-xl border border-[#593A2B]/20 bg-[#F5EBDD]/60 p-4">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#593A2B]">
                  Extracted Text Preview
                </p>
                <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap font-mono text-xs leading-relaxed text-[#30251F]">
                  {meta.extracted_preview}
                </pre>
              </div>
            ) : (
              <p className="rounded-xl border border-dashed border-[#593A2B]/25 p-4 text-sm text-[#30251F]/70">
                No plain text was extracted from this document.
              </p>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
