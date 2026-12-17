import * as Dialog from '@radix-ui/react-dialog'
import { Check, Edit3, X, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { Button } from '@/components/ui/Button'
import { REVIEW_STATUS } from '@/config/constants'
import { cn } from '@/lib/cn'
import { reviewFinding } from '@/store/slices/findingsSlice'

export function HumanReviewModal({ finding, open, onClose }) {
  const dispatch = useDispatch()
  const reviewing = useSelector((state) => state.findings.reviewing)
  const [statusChoice, setStatusChoice] = useState(REVIEW_STATUS.APPROVED)
  const [editedValue, setEditedValue] = useState(finding?.extracted_value || '')
  const [notes, setNotes] = useState(finding?.review_notes || '')
  const [validationError, setValidationError] = useState('')

  const handleOpenChange = (nextOpen) => {
    if (!nextOpen) {
      setValidationError('')
      onClose?.()
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setValidationError('')

    if (statusChoice === REVIEW_STATUS.EDITED && !editedValue.trim()) {
      setValidationError('Please enter the corrected value before saving.')
      return
    }

    const result = await dispatch(
      reviewFinding({
        findingId: finding.id,
        reviewStatus: statusChoice,
        editedValue: statusChoice === REVIEW_STATUS.EDITED ? editedValue.trim() : null,
        reviewNotes: notes.trim() || null,
      }),
    )

    if (reviewFinding.fulfilled.match(result)) {
      onClose?.()
    } else {
      setValidationError(result.payload || 'Review update failed.')
    }
  }

  if (!finding) return null

  return (
    <Dialog.Root open={open} onOpenChange={handleOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl border border-slate-200 bg-surface p-6 text-ink shadow-2xl">
          <div className="flex items-start justify-between gap-3">
            <div>
              <Dialog.Title className="text-lg font-bold text-ink">
                Verify Extracted Finding
              </Dialog.Title>
              <Dialog.Description className="mt-0.5 font-mono text-sm text-accent">
                {finding.field_key} · Page {finding.page_number}
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close modal"
                className="cursor-pointer rounded-lg p-1 text-ink-muted hover:bg-elevated hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>

          <div className="mt-4 rounded-lg border border-slate-200 bg-canvas p-3.5 text-sm">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
              Source Evidence
            </p>
            <p className="mt-1 leading-relaxed text-ink">&ldquo;{finding.evidence_quote}&rdquo;</p>
          </div>

          {validationError ? (
            <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm font-medium text-rose-700">
              {validationError}
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="mt-4 space-y-4">
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setStatusChoice(REVIEW_STATUS.APPROVED)}
                className={cn(
                  'inline-flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-semibold transition',
                  statusChoice === REVIEW_STATUS.APPROVED
                    ? 'border-emerald-300 bg-emerald-50 text-emerald-700'
                    : 'border-slate-200 bg-canvas text-ink-muted hover:text-ink',
                )}
              >
                <Check className="h-3.5 w-3.5" />
                <span>Approve</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  setStatusChoice(REVIEW_STATUS.EDITED)
                  if (!editedValue) setEditedValue(finding.extracted_value)
                }}
                className={cn(
                  'inline-flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-semibold transition',
                  statusChoice === REVIEW_STATUS.EDITED
                    ? 'border-blue-300 bg-blue-50 text-accent'
                    : 'border-slate-200 bg-canvas text-ink-muted hover:text-ink',
                )}
              >
                <Edit3 className="h-3.5 w-3.5" />
                <span>Edit</span>
              </button>

              <button
                type="button"
                onClick={() => setStatusChoice(REVIEW_STATUS.REJECTED)}
                className={cn(
                  'inline-flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-semibold transition',
                  statusChoice === REVIEW_STATUS.REJECTED
                    ? 'border-rose-300 bg-rose-50 text-rose-700'
                    : 'border-slate-200 bg-canvas text-ink-muted hover:text-ink',
                )}
              >
                <XCircle className="h-3.5 w-3.5" />
                <span>Reject</span>
              </button>
            </div>

            {statusChoice === REVIEW_STATUS.EDITED ? (
              <label className="block space-y-1 text-sm font-semibold text-ink">
                <span>Corrected Extracted Value</span>
                <input
                  type="text"
                  required
                  value={editedValue}
                  onChange={(e) => setEditedValue(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-surface px-3 py-2 text-sm font-normal text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
                />
              </label>
            ) : null}

            <label className="block space-y-1 text-sm font-semibold text-ink">
              <span>Reviewer Notes (Optional)</span>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Reason for approval, edit, or rejection..."
                className="w-full rounded-lg border border-slate-200 bg-surface px-3 py-2 text-sm font-normal text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
              />
            </label>

            <div className="flex justify-end gap-2">
              <Dialog.Close asChild>
                <Button variant="secondary">Cancel</Button>
              </Dialog.Close>
              <Button type="submit" disabled={reviewing}>
                {reviewing ? 'Saving...' : 'Save Review'}
              </Button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
