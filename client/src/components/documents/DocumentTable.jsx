import { Download, ExternalLink, FileText, Layers, RefreshCw, Trash2 } from 'lucide-react'
import { useDispatch, useSelector } from 'react-redux'
import { Link } from 'react-router'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Tooltip } from '@/components/ui/Tooltip'
import { DOCUMENT_STATUS, ROLES } from '@/config/constants'
import {
  deleteDocument,
  downloadDocument,
  fetchDocumentChunks,
  reingestDocument,
} from '@/store/slices/documentsSlice'

const STATUS_VARIANTS = {
  [DOCUMENT_STATUS.UPLOADED]: 'accent',
  [DOCUMENT_STATUS.PROCESSING]: 'warning',
  [DOCUMENT_STATUS.READY]: 'success',
  [DOCUMENT_STATUS.FAILED]: 'danger',
}

function formatBytes(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function DocumentTable({ documents, onInspectChunks }) {
  const dispatch = useDispatch()
  const user = useSelector((state) => state.auth.user)
  const tasksByDocId = useSelector((state) => state.documents.tasksByDocId)
  const canDelete = user?.role === ROLES.ADMIN || user?.role === ROLES.REVIEWER

  if (!documents.length) {
    return (
      <div className="rounded-lg border border-slate-200 bg-canvas p-10 text-center">
        <FileText className="mx-auto h-8 w-8 text-slate-400" />
        <p className="mt-3 text-base font-semibold text-ink">No documents uploaded yet</p>
        <p className="mt-1 text-sm text-ink-muted">
          Upload a PDF or DOCX above to parse pages, classify type, and index vectors in MongoDB Atlas.
        </p>
      </div>
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 bg-canvas/70 text-xs uppercase tracking-wide text-ink-muted">
          <tr>
            <th className="py-3 pl-3 pr-4">Document</th>
            <th className="py-3 pr-4">Type</th>
            <th className="py-3 pr-4">Size</th>
            <th className="py-3 pr-4">Status</th>
            <th className="py-3 pr-4">Uploaded</th>
            <th className="py-3 pr-3 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {documents.map((doc) => {
            const task = tasksByDocId[doc.id]
            return (
              <tr key={doc.id} className="transition hover:bg-blue-50/40">
                <td className="py-3 pl-3 pr-4">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-blue-50 text-accent">
                      <FileText className="h-3.5 w-3.5" />
                    </div>
                    <div>
                      <p className="font-semibold text-ink">{doc.filename}</p>
                      <p className="font-mono text-xs text-ink-muted">
                        v{doc.version}
                        {doc.page_count ? ` · ${doc.page_count} pg` : ''}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="py-3 pr-4 font-medium uppercase text-ink-muted">{doc.doc_type}</td>
                <td className="py-3 pr-4 font-mono tabular-nums text-ink-muted">
                  {formatBytes(doc.size_bytes)}
                </td>
                <td className="py-3 pr-4">
                  <div className="flex flex-col gap-1">
                    <div className="flex items-center gap-2">
                      <Badge variant={STATUS_VARIANTS[doc.status] || 'default'}>
                        {doc.status}
                      </Badge>
                      {task ? (
                        <span className="font-mono text-xs text-ink-muted">
                          {task.progress}%
                        </span>
                      ) : null}
                    </div>
                    {task?.error_message ? (
                      <p className="max-w-[220px] truncate text-xs text-danger" title={task.error_message}>
                        {task.error_message}
                      </p>
                    ) : null}
                  </div>
                </td>
                <td className="py-3 pr-4 text-ink-muted">
                  {new Date(doc.created_at).toLocaleString()}
                </td>
                <td className="py-3 pr-3 text-right">
                  <div className="inline-flex items-center gap-1.5">
                    {doc.status === DOCUMENT_STATUS.READY ? (
                      <>
                        <Link
                          to={`/documents/${doc.id}`}
                          className="inline-flex items-center gap-1 rounded-md bg-accent px-2.5 py-1 text-xs font-semibold text-white shadow-2xs transition hover:bg-accent-strong"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                          <span>Workspace</span>
                        </Link>
                        <Button
                          variant="secondary"
                          size="xs"
                          onClick={() =>
                            onInspectChunks
                              ? onInspectChunks(doc)
                              : dispatch(fetchDocumentChunks(doc.id))
                          }
                        >
                          <Layers className="h-3.5 w-3.5" />
                          <span>Chunks</span>
                        </Button>
                      </>
                    ) : (
                      <Button
                        variant="secondary"
                        size="xs"
                        onClick={() => dispatch(reingestDocument(doc.id))}
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        <span>Index</span>
                      </Button>
                    )}

                    <Tooltip content="Download original document">
                      <Button
                        variant="secondary"
                        size="xs"
                        onClick={() => dispatch(downloadDocument(doc.id))}
                      >
                        <Download className="h-3.5 w-3.5" />
                        <span>Download</span>
                      </Button>
                    </Tooltip>

                    {canDelete ? (
                      <Tooltip content="Delete document">
                        <Button
                          variant="secondary"
                          size="xs"
                          aria-label="Delete document"
                          onClick={() => dispatch(deleteDocument(doc.id))}
                          className="px-1.5 hover:border-rose-300 hover:bg-rose-50 hover:text-danger"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </Tooltip>
                    ) : null}
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
