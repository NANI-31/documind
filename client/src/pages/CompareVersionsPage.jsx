import { GitCompareArrows } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { Link } from 'react-router'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardDescription } from '@/components/ui/Card'
import { Select } from '@/components/ui/Select'
import { apiClient } from '@/lib/apiClient'
import { fetchDocuments } from '@/store/slices/documentsSlice'

const CHANGE_VARIANTS = {
  changed: 'warning',
  added: 'success',
  removed: 'danger',
  unchanged: 'default',
}

export default function CompareVersionsPage() {
  const dispatch = useDispatch()
  const documents = useSelector((state) => state.documents.items)
  const [baseId, setBaseId] = useState('')
  const [targetId, setTargetId] = useState('')
  const [comparison, setComparison] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!documents.length) {
      dispatch(fetchDocuments())
    }
  }, [dispatch, documents.length])

  const effectiveBaseId = baseId || documents[0]?.id || ''
  const effectiveTargetId = targetId || documents[1]?.id || documents[0]?.id || ''
  const documentOptions = documents.map((d) => ({
    value: d.id,
    label: `${d.filename} (v${d.version})`,
  }))

  const handleCompare = async (event) => {
    event.preventDefault()
    if (!effectiveBaseId || !effectiveTargetId) return
    setLoading(true)
    setError('')
    try {
      const res = await apiClient.get('/documents/compare', {
        params: { base_id: effectiveBaseId, target_id: effectiveTargetId },
      })
      setComparison(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to compare documents.')
      setComparison(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex items-center gap-2 text-2xl font-bold tracking-tight text-ink">
          <GitCompareArrows className="h-5 w-5 text-accent" />
          <span>Compare Document Clauses &amp; Versions</span>
        </div>
        <CardDescription>
          Compare structured extracted findings between two document versions (extract findings on both documents first).
        </CardDescription>

        {documents.length < 2 ? (
          <div className="mt-5 rounded-lg border border-slate-200 bg-canvas p-5 text-sm text-ink-muted">
            Upload at least two documents in the{' '}
            <Link to="/documents" className="font-semibold text-accent hover:underline">
              Document Library
            </Link>{' '}
            and run <strong className="text-ink">Extract Findings</strong> on each to compare them here.
          </div>
        ) : (
          <form onSubmit={handleCompare} className="mt-5 grid gap-3 sm:grid-cols-12 sm:items-end">
            <div className="space-y-1 text-sm font-medium text-ink-muted sm:col-span-5">
              <span>Base Document (v1)</span>
              <Select
                value={effectiveBaseId}
                onValueChange={setBaseId}
                options={documentOptions}
                ariaLabel="Base Document"
              />
            </div>

            <div className="space-y-1 text-sm font-medium text-ink-muted sm:col-span-5">
              <span>Target Document (v2)</span>
              <Select
                value={effectiveTargetId}
                onValueChange={setTargetId}
                options={documentOptions}
                ariaLabel="Target Document"
              />
            </div>

            <Button type="submit" disabled={loading} className="sm:col-span-2">
              {loading ? 'Comparing...' : 'Compare'}
            </Button>
          </form>
        )}

        {error ? (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm font-medium text-rose-700">
            {error}
          </div>
        ) : null}
      </Card>

      {comparison ? (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-base font-semibold text-ink">
                {comparison.base_document.filename} vs. {comparison.target_document.filename}
              </h2>
              <p className="mt-0.5 text-sm text-ink-muted">
                Field-level diff across extracted clauses and risk tags
              </p>
            </div>

            <div className="flex flex-wrap gap-2 font-mono text-xs">
              {Object.entries(comparison.summary_counts).map(([key, count]) => (
                <Badge key={key} variant={CHANGE_VARIANTS[key] || 'default'}>
                  {key}: {count}
                </Badge>
              ))}
            </div>
          </div>

          {!comparison.diffs.length ? (
            <p className="mt-5 text-sm text-ink-muted">
              No extracted findings found on these documents yet. Open their Workspaces and click Extract Findings.
            </p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-canvas/70 text-xs uppercase tracking-wide text-ink-muted">
                  <tr>
                    <th className="py-2.5 pl-3 pr-4">Field</th>
                    <th className="py-2.5 pr-4">Status</th>
                    <th className="py-2.5 pr-4">Base Value</th>
                    <th className="py-2.5 pr-3">Target Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {comparison.diffs.map((row) => (
                    <tr key={row.field_key} className="hover:bg-blue-50/30">
                      <td className="py-3 pl-3 pr-4 font-mono font-semibold text-accent">
                        {row.field_key}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant={CHANGE_VARIANTS[row.change_type] || 'default'}>
                          {row.change_type}
                        </Badge>
                      </td>
                      <td className="py-3 pr-4 text-ink-muted">
                        {row.base_value ? (
                          <>
                            <span>{row.base_value}</span>
                            {row.base_page ? (
                              <span className="ml-1.5 font-mono text-xs text-slate-400">
                                (Pg {row.base_page})
                              </span>
                            ) : null}
                          </>
                        ) : (
                          <span className="italic text-slate-400">—</span>
                        )}
                      </td>
                      <td className="py-3 pr-3 font-medium text-ink">
                        {row.target_value ? (
                          <>
                            <span>{row.target_value}</span>
                            {row.target_page ? (
                              <span className="ml-1.5 font-mono text-xs text-accent">
                                (Pg {row.target_page})
                              </span>
                            ) : null}
                          </>
                        ) : (
                          <span className="italic text-slate-400">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      ) : null}
    </div>
  )
}
