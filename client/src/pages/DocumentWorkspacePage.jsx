import * as Tabs from '@radix-ui/react-tabs'
import { ArrowLeft, Download, FileText, History, Plus, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { Link, useParams } from 'react-router'
import { FindingsTable } from '@/components/findings/FindingsTable'
import { RagChatPanel } from '@/components/qa/RagChatPanel'
import { Button } from '@/components/ui/Button'
import { Tooltip } from '@/components/ui/Tooltip'
import { cn } from '@/lib/cn'
import {
  clearCurrentDocument,
  downloadDocument,
  fetchDocumentChunks,
  fetchDocumentDetail,
} from '@/store/slices/documentsSlice'
import {
  clearFindingsState,
  fetchDocumentFindings,
  setDocumentSummary,
} from '@/store/slices/findingsSlice'
import {
  deleteConversation,
  fetchConversations,
  resetActiveChat,
  selectConversation,
} from '@/store/slices/qaSlice'

export default function DocumentWorkspacePage() {
  const { documentId } = useParams()
  const dispatch = useDispatch()
  const { chunks, currentDocument: docDetail, detailLoading } = useSelector(
    (state) => state.documents,
  )
  const findingsCount = useSelector((state) => state.findings.items.length)
  const { conversations, activeConversationId } = useSelector((state) => state.qa)
  const [activeChunkId, setActiveChunkId] = useState(null)
  const [pageFilter, setPageFilter] = useState('all')
  const [rightTab, setRightTab] = useState('qa')
  const chunkRefs = useRef({})

  useEffect(() => {
    if (!documentId) return undefined

    dispatch(clearFindingsState())
    dispatch(clearCurrentDocument())
    dispatch(fetchDocumentDetail(documentId))
    dispatch(fetchDocumentChunks(documentId))
    dispatch(fetchDocumentFindings(documentId))
    dispatch(fetchConversations(documentId))
    dispatch(resetActiveChat())
    return undefined
  }, [dispatch, documentId])

  useEffect(() => {
    if (docDetail?.id === documentId && docDetail.summary) {
      dispatch(setDocumentSummary(docDetail.summary))
    }
  }, [dispatch, docDetail, documentId])

  const pages = Array.from(new Set(chunks.map((c) => c.page_number))).sort((a, b) => a - b)
  const visibleChunks =
    pageFilter === 'all'
      ? chunks
      : chunks.filter((c) => String(c.page_number) === String(pageFilter))

  const handleSelectCitation = (citation) => {
    setPageFilter('all')
    setActiveChunkId(citation.chunk_id)
    window.requestAnimationFrame(() => {
      const target = chunkRefs.current[citation.chunk_id]
      target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    })
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/documents"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-surface px-3 py-1.5 text-sm font-medium text-ink-muted shadow-2xs transition hover:border-slate-300 hover:text-ink"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Library</span>
          </Link>

          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">
              {docDetail?.filename || (detailLoading ? 'Loading document...' : 'Document Workspace')}
            </h1>
            {docDetail ? (
              <p className="font-mono text-xs text-ink-muted">
                {docDetail.doc_type.toUpperCase()} · v{docDetail.version} ·{' '}
                {docDetail.page_count || pages.length} pages · {chunks.length} chunks
              </p>
            ) : null}
          </div>
        </div>

        {docDetail ? (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => dispatch(downloadDocument(docDetail.id))}
          >
            <Download className="h-3.5 w-3.5" />
            <span>Download Original</span>
          </Button>
        ) : null}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="flex min-h-[460px] flex-col rounded-xl border border-slate-200 bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] lg:col-span-6 lg:h-[calc(100vh-11rem)]">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <div className="flex items-center gap-2 text-base font-semibold text-ink">
              <FileText className="h-4 w-4 text-accent" />
              <span>Document Pages &amp; Chunks</span>
            </div>

            <div className="flex flex-wrap gap-1">
              <button
                type="button"
                onClick={() => setPageFilter('all')}
                className={cn(
                  'cursor-pointer rounded-md px-2.5 py-0.5 text-xs font-semibold transition',
                  pageFilter === 'all'
                    ? 'bg-accent text-white'
                    : 'border border-slate-200 bg-canvas text-ink-muted hover:text-ink',
                )}
              >
                All
              </button>
              {pages.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setPageFilter(String(p))}
                  className={cn(
                    'cursor-pointer rounded-md px-2.5 py-0.5 text-xs font-semibold transition',
                    pageFilter === String(p)
                      ? 'bg-accent text-white'
                      : 'border border-slate-200 bg-canvas text-ink-muted hover:text-ink',
                  )}
                >
                  Pg {p}
                </button>
              ))}
            </div>
          </div>

          <div className="custom-scrollbar stable-scrollbar mt-4 flex-1 space-y-3 overflow-y-auto pr-1.5">
            {visibleChunks.map((chunk) => (
              <div
                key={chunk.id}
                ref={(el) => {
                  chunkRefs.current[chunk.id] = el
                }}
                className={cn(
                  'rounded-lg border p-4 text-sm transition',
                  activeChunkId === chunk.id
                    ? 'border-accent bg-blue-50/70 ring-1 ring-accent/30'
                    : 'border-slate-200 bg-canvas/60',
                )}
              >
                <div className="flex items-center justify-between text-xs text-ink-muted">
                  <span className="font-mono font-semibold text-accent">
                    Page {chunk.page_number} · Chunk #{chunk.chunk_index}
                  </span>
                  {chunk.section_heading ? (
                    <span className="truncate pl-2">{chunk.section_heading}</span>
                  ) : null}
                </div>
                <p className="mt-2 whitespace-pre-wrap leading-relaxed text-ink">{chunk.text}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-4 lg:col-span-6">
          <Tabs.Root value={rightTab} onValueChange={setRightTab} className="space-y-3">
            <Tabs.List className="inline-flex rounded-lg border border-slate-200 bg-surface p-1 shadow-2xs">
              <Tabs.Trigger
                value="qa"
                className="cursor-pointer rounded-md px-4 py-1.5 text-sm font-semibold text-ink-muted transition data-[state=active]:bg-accent data-[state=active]:text-white"
              >
                Grounded Q&amp;A
              </Tabs.Trigger>
              <Tabs.Trigger
                value="findings"
                className="cursor-pointer rounded-md px-4 py-1.5 text-sm font-semibold text-ink-muted transition data-[state=active]:bg-accent data-[state=active]:text-white"
              >
                Structured Findings ({findingsCount})
              </Tabs.Trigger>
            </Tabs.List>

            <Tabs.Content value="qa" className="space-y-4">
              <RagChatPanel
                documentId={documentId}
                activeChunkId={activeChunkId}
                onSelectCitation={handleSelectCitation}
              />

              {conversations.length > 0 ? (
                <div className="rounded-xl border border-slate-200 bg-surface p-4 shadow-2xs">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-1.5 text-sm font-semibold text-ink">
                      <History className="h-4 w-4 text-accent" />
                      <span>Saved Conversations</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => dispatch(resetActiveChat())}
                      className="inline-flex cursor-pointer items-center gap-1 text-xs font-semibold text-accent hover:underline"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      <span>New Chat</span>
                    </button>
                  </div>

                  <div className="mt-2.5 space-y-1.5">
                    {conversations.map((conv) => (
                      <div
                        key={conv.id}
                        className={cn(
                          'flex items-center justify-between rounded-lg border px-3 py-2 text-sm',
                          activeConversationId === conv.id
                            ? 'border-accent bg-blue-50/70'
                            : 'border-slate-200 bg-canvas',
                        )}
                      >
                        <button
                          type="button"
                          onClick={() => dispatch(selectConversation(conv))}
                          className="flex-1 cursor-pointer truncate text-left font-medium text-ink hover:text-accent"
                        >
                          {conv.title}
                        </button>
                        <Tooltip content="Delete conversation">
                          <button
                            type="button"
                            onClick={() => dispatch(deleteConversation(conv.id))}
                            aria-label="Delete conversation"
                            className="ml-2 cursor-pointer text-ink-muted hover:text-danger"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </Tooltip>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}
            </Tabs.Content>

            <Tabs.Content value="findings">
              <FindingsTable documentId={documentId} onJumpToChunk={handleSelectCitation} />
            </Tabs.Content>
          </Tabs.Root>
        </div>
      </div>
    </div>
  )
}
