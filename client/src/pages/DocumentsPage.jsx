import * as Tabs from '@radix-ui/react-tabs'
import { ExternalLink, FolderOpen, Plus, Search, Sparkles, UploadCloud } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { Link, useSearchParams } from 'react-router'
import { ChunksDrawer } from '@/components/documents/ChunksDrawer'
import { DocumentTable } from '@/components/documents/DocumentTable'
import { UploadDropzone } from '@/components/documents/UploadDropzone'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardDescription, CardTitle } from '@/components/ui/Card'
import { Select } from '@/components/ui/Select'
import { DOCUMENT_STATUS } from '@/config/constants'
import { useTaskPolling } from '@/hooks/useTaskPolling'
import {
  clearSearchHits,
  clearSelectedChunks,
  fetchDocumentChunks,
  fetchDocuments,
  semanticSearchDocuments,
} from '@/store/slices/documentsSlice'

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: DOCUMENT_STATUS.UPLOADED, label: 'Uploaded' },
  { value: DOCUMENT_STATUS.PROCESSING, label: 'Processing' },
  { value: DOCUMENT_STATUS.READY, label: 'Ready' },
  { value: DOCUMENT_STATUS.FAILED, label: 'Failed' },
]

export default function DocumentsPage() {
  const dispatch = useDispatch()
  const [searchParams, setSearchParams] = useSearchParams()
  const { items, status, chunks, chunksLoading, searchHits, searching } = useSelector(
    (state) => state.documents,
  )
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [semanticQuery, setSemanticQuery] = useState('')
  const [drawerDoc, setDrawerDoc] = useState(null)

  const rawTab = searchParams.get('tab')
  const activeTab = rawTab === 'search' || rawTab === 'upload' ? rawTab : 'library'

  const setActiveTab = (nextTab) => {
    if (nextTab === 'search' || nextTab === 'upload') {
      setSearchParams({ tab: nextTab })
    } else {
      setSearchParams({})
    }
  }

  useTaskPolling(2000)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      dispatch(fetchDocuments({ status: statusFilter, search }))
    }, 200)
    return () => window.clearTimeout(timer)
  }, [dispatch, search, statusFilter])

  const handleSemanticSearch = (event) => {
    event.preventDefault()
    if (semanticQuery.trim().length < 2) return
    dispatch(semanticSearchDocuments({ query: semanticQuery.trim(), limit: 5 }))
  }

  const handleInspectChunks = (doc) => {
    setDrawerDoc(doc)
    dispatch(fetchDocumentChunks(doc.id))
  }

  const handleCloseDrawer = () => {
    setDrawerDoc(null)
    dispatch(clearSelectedChunks())
  }

  return (
    <Tabs.Root value={activeTab} onValueChange={setActiveTab} className="space-y-6">
      <div className="rounded-xl border border-slate-200/90 bg-surface px-5 pt-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] sm:px-6 sm:pt-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">Documents</h1>
            <p className="mt-1 text-sm text-ink-muted">
              Manage your organization&apos;s contracts, policies, vector search, and document ingestion pipeline.
            </p>
          </div>

          {activeTab !== 'upload' ? (
            <Button size="sm" onClick={() => setActiveTab('upload')}>
              <Plus className="h-3.5 w-3.5" />
              <span>Upload Document</span>
            </Button>
          ) : (
            <Button variant="secondary" size="sm" onClick={() => setActiveTab('library')}>
              <FolderOpen className="h-3.5 w-3.5" />
              <span>Back to Library</span>
            </Button>
          )}
        </div>

        <Tabs.List className="mt-5 flex flex-wrap gap-6 border-t border-slate-100">
          <Tabs.Trigger
            value="library"
            className="inline-flex cursor-pointer items-center gap-2 border-b-2 border-transparent py-3 text-sm font-semibold text-ink-muted transition hover:text-ink data-[state=active]:border-accent data-[state=active]:text-accent"
          >
            <FolderOpen className="h-4 w-4" />
            <span>Document Library</span>
            <Badge variant="default" className="px-2 py-0 text-xs">
              {items.length}
            </Badge>
          </Tabs.Trigger>

          <Tabs.Trigger
            value="search"
            className="inline-flex cursor-pointer items-center gap-2 border-b-2 border-transparent py-3 text-sm font-semibold text-ink-muted transition hover:text-ink data-[state=active]:border-accent data-[state=active]:text-accent"
          >
            <Sparkles className="h-4 w-4" />
            <span>Semantic Search</span>
            {searchHits.length > 0 ? (
              <Badge variant="accent" className="px-2 py-0 text-xs">
                {searchHits.length}
              </Badge>
            ) : null}
          </Tabs.Trigger>

          <Tabs.Trigger
            value="upload"
            className="inline-flex cursor-pointer items-center gap-2 border-b-2 border-transparent py-3 text-sm font-semibold text-ink-muted transition hover:text-ink data-[state=active]:border-accent data-[state=active]:text-accent"
          >
            <UploadCloud className="h-4 w-4" />
            <span>Upload Document</span>
          </Tabs.Trigger>
        </Tabs.List>
      </div>

      <Tabs.Content value="library" className="space-y-6">
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <CardTitle>Organization Documents ({items.length})</CardTitle>

            <div className="flex flex-wrap items-center gap-2.5">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-ink-muted" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search filename..."
                  className="rounded-lg border border-slate-200 bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
                />
              </div>

              <div className="w-44">
                <Select
                  value={statusFilter}
                  onValueChange={setStatusFilter}
                  options={STATUS_OPTIONS}
                  ariaLabel="Filter by document status"
                />
              </div>
            </div>
          </div>

          <div className="mt-5">
            {status === 'loading' && !items.length ? (
              <p className="text-sm text-ink-muted">Loading organization documents...</p>
            ) : (
              <DocumentTable documents={items} onInspectChunks={handleInspectChunks} />
            )}
          </div>
        </Card>
      </Tabs.Content>

      <Tabs.Content value="search" className="space-y-6">
        <Card>
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-accent" />
            <CardTitle>Semantic Vector Search (Tenant Pre-Filtered)</CardTitle>
          </div>
          <CardDescription>
            Query across all indexed organization documents using 384-dim MongoDB Atlas Vector Search.
          </CardDescription>

          <form onSubmit={handleSemanticSearch} className="mt-4 flex flex-wrap gap-2.5">
            <input
              type="text"
              value={semanticQuery}
              onChange={(e) => setSemanticQuery(e.target.value)}
              placeholder="Search clauses, termination notice, payment terms..."
              className="min-w-[260px] flex-1 rounded-lg border border-slate-200 bg-surface px-3.5 py-2 text-sm text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
            />
            <Button type="submit" disabled={searching || semanticQuery.trim().length < 2}>
              {searching ? 'Searching...' : 'Search Vectors'}
            </Button>
            {searchHits.length > 0 ? (
              <Button
                variant="secondary"
                onClick={() => {
                  setSemanticQuery('')
                  dispatch(clearSearchHits())
                }}
              >
                Clear
              </Button>
            ) : null}
          </form>

          {searchHits.length > 0 ? (
            <div className="mt-5 space-y-3">
              {searchHits.map((hit) => (
                <div
                  key={hit.chunk_id}
                  className="rounded-lg border border-slate-200 bg-canvas p-4 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-ink">
                      {hit.filename} · Page {hit.page_number}
                    </span>
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-xs font-semibold text-accent">
                        Score {hit.score.toFixed(3)}
                      </span>
                      <Link
                        to={`/documents/${hit.document_id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-accent hover:underline"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        <span>Open</span>
                      </Link>
                    </div>
                  </div>
                  <p className="mt-1.5 leading-relaxed text-ink-muted">{hit.text}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="mt-5 rounded-lg border border-slate-200 bg-canvas p-8 text-center text-sm text-ink-muted">
              Enter a natural-language question or clause phrase above to search matching passages across your organization&apos;s documents.
            </div>
          )}
        </Card>
      </Tabs.Content>

      <Tabs.Content value="upload" className="space-y-6">
        <Card>
          <h2 className="text-lg font-bold tracking-tight text-ink">Upload New Document</h2>
          <CardDescription>
            Upload a PDF or DOCX document to parse pages, classify document type, and index 384-dim vectors in MongoDB Atlas.
          </CardDescription>

          <div className="mt-5">
            <UploadDropzone onSuccess={() => dispatch(fetchDocuments({ status: statusFilter, search }))} />
          </div>

          <div className="mt-6 grid gap-3 border-t border-slate-100 pt-5 sm:grid-cols-3">
            <div className="rounded-lg border border-slate-200 bg-canvas p-3.5 text-sm">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Supported Formats
              </p>
              <p className="mt-1 font-semibold text-ink">.pdf &amp; .docx (up to 15 MB)</p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-canvas p-3.5 text-sm">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Ingestion Pipeline
              </p>
              <p className="mt-1 font-semibold text-ink">Parse → Classify → 900/150 Chunk</p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-canvas p-3.5 text-sm">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Storage &amp; Indexing
              </p>
              <p className="mt-1 font-semibold text-ink">Cloudflare R2 + Atlas 384-dim</p>
            </div>
          </div>
        </Card>
      </Tabs.Content>

      <ChunksDrawer
        doc={drawerDoc}
        chunks={chunks}
        loading={chunksLoading}
        onClose={handleCloseDrawer}
      />
    </Tabs.Root>
  )
}
