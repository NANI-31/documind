import { AlertTriangle, CheckCircle2, ClipboardList, RefreshCw, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { HumanReviewModal } from '@/components/findings/HumanReviewModal'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { REVIEW_STATUS, ROLES } from '@/config/constants'
import { cn } from '@/lib/cn'
import { extractDocumentFindings } from '@/store/slices/findingsSlice'

const RISK_VARIANTS = {
  high: 'danger',
  medium: 'warning',
  low: 'success',
}

const REVIEW_VARIANTS = {
  [REVIEW_STATUS.PENDING]: 'default',
  [REVIEW_STATUS.APPROVED]: 'success',
  [REVIEW_STATUS.EDITED]: 'accent',
  [REVIEW_STATUS.REJECTED]: 'danger',
}

export function FindingsTable({ documentId, onJumpToChunk }) {
  const dispatch = useDispatch()
  const user = useSelector((state) => state.auth.user)
  const { items, summary, warnings, loading, extracting, error } = useSelector(
    (state) => state.findings,
  )
  const [riskFilter, setRiskFilter] = useState('all')
  const [selectedFinding, setSelectedFinding] = useState(null)

  const canReview = user?.role === ROLES.ADMIN || user?.role === ROLES.REVIEWER
  const visibleItems =
    riskFilter === 'all' ? items : items.filter((item) => item.risk_level === riskFilter)

  return (
    <div className="flex min-h-[420px] flex-col rounded-xl border border-slate-200 bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] lg:h-[calc(100vh-17.5rem)]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-accent">
            <ClipboardList className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-ink">
              Structured Findings (Instructor + Pydantic v2)
            </h2>
            <p className="text-xs text-ink-muted">
              Schema-validated clauses with risk levels and human verification
            </p>
          </div>
        </div>

        <Button
          size="sm"
          disabled={extracting}
          onClick={() => dispatch(extractDocumentFindings(documentId))}
        >
          {extracting ? (
            <RefreshCw className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          <span>{extracting ? 'Extracting...' : items.length ? 'Re-extract' : 'Extract Findings'}</span>
        </Button>
      </div>

      {error ? (
        <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm font-medium text-rose-700">
          {error}
        </div>
      ) : null}

      {summary ? (
        <div className="mt-3 rounded-lg border border-slate-200 bg-canvas p-3.5 text-sm leading-relaxed text-ink">
          <span className="font-semibold text-accent">Executive Summary: </span>
          {summary}
        </div>
      ) : null}

      {warnings.length > 0 ? (
        <div className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800">
          {warnings[0]}
        </div>
      ) : null}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-1.5">
          {['all', 'high', 'medium', 'low'].map((lvl) => (
            <button
              key={lvl}
              type="button"
              onClick={() => setRiskFilter(lvl)}
              className={cn(
                'cursor-pointer rounded-md px-2.5 py-0.5 text-[11px] font-semibold uppercase transition',
                riskFilter === lvl
                  ? 'bg-accent text-white'
                  : 'border border-slate-200 bg-canvas text-ink-muted hover:text-ink',
              )}
            >
              {lvl}
            </button>
          ))}
        </div>
        <span className="font-mono text-xs text-ink-muted">
          {visibleItems.length} showing
        </span>
      </div>

      <div className="custom-scrollbar stable-scrollbar mt-3 flex-1 space-y-2.5 overflow-y-auto pr-1.5">
        {loading && !items.length ? (
          <p className="text-sm text-ink-muted">Loading extracted findings...</p>
        ) : !visibleItems.length ? (
          <div className="rounded-lg border border-slate-200 bg-canvas p-8 text-center text-sm text-ink-muted">
            No structured findings yet. Click <strong className="text-ink">Extract Findings</strong>{' '}
            above to run Instructor + Pydantic v2 extraction.
          </div>
        ) : (
          visibleItems.map((finding) => (
            <div
              key={finding.id}
              className="rounded-lg border border-slate-200 bg-canvas/70 p-4 text-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold text-accent">{finding.field_key}</span>
                  <Badge variant={RISK_VARIANTS[finding.risk_level] || 'success'}>
                    {finding.risk_level === 'high' ? <AlertTriangle className="h-2.5 w-2.5" /> : null}
                    {finding.risk_level}
                  </Badge>
                  <Badge variant={REVIEW_VARIANTS[finding.review_status] || 'default'}>
                    {finding.review_status === REVIEW_STATUS.APPROVED ? (
                      <CheckCircle2 className="h-2.5 w-2.5" />
                    ) : null}
                    {finding.review_status}
                  </Badge>
                </div>

                <span className="font-mono text-xs text-ink-muted">
                  {Math.round(Number(finding.confidence || 0) * 100)}% conf
                </span>
              </div>

              <p className="mt-1.5 text-base font-semibold text-ink">{finding.extracted_value}</p>

              <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-2">
                <button
                  type="button"
                  onClick={() =>
                    onJumpToChunk?.({
                      chunk_id: finding.chunk_id,
                      page_number: finding.page_number,
                    })
                  }
                  className="max-w-[75%] cursor-pointer truncate text-left text-xs text-ink-muted hover:text-accent"
                  title={finding.evidence_quote}
                >
                  <span className="font-mono font-semibold text-accent">
                    [Page {finding.page_number}]
                  </span>{' '}
                  &ldquo;{finding.evidence_quote}&rdquo;
                </button>

                {canReview ? (
                  <Button
                    variant="secondary"
                    size="xs"
                    onClick={() => setSelectedFinding(finding)}
                  >
                    Review
                  </Button>
                ) : null}
              </div>
            </div>
          ))
        )}
      </div>

      {selectedFinding ? (
        <HumanReviewModal
          key={selectedFinding.id}
          finding={selectedFinding}
          open={Boolean(selectedFinding)}
          onClose={() => setSelectedFinding(null)}
        />
      ) : null}
    </div>
  )
}
