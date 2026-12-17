import { BookmarkCheck } from 'lucide-react'
import { cn } from '@/lib/cn'

export function RetrievedChunkCard({ citation, isActive = false, onSelect }) {
  return (
    <button
      type="button"
      onClick={() => onSelect?.(citation)}
      className={cn(
        'w-full cursor-pointer rounded-lg border p-3.5 text-left text-sm transition',
        isActive
          ? 'border-accent bg-blue-50/80'
          : 'border-slate-200 bg-surface hover:border-blue-300',
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 font-semibold text-accent">
          <BookmarkCheck className="h-3.5 w-3.5" />
          <span>
            {citation.filename} · Page {citation.page_number}
          </span>
        </span>
        <span className="font-mono text-xs text-ink-muted">
          sim {Number(citation.score || 0).toFixed(3)}
        </span>
      </div>
      <p className="mt-1.5 line-clamp-3 text-xs leading-relaxed text-ink-muted">{citation.quote}</p>
    </button>
  )
}
