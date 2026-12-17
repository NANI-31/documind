import { ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Card, CardDescription } from '@/components/ui/Card'
import { apiClient } from '@/lib/apiClient'

export default function AuditLogsPage() {
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    apiClient
      .get('/audit-logs')
      .then((res) => {
        if (active) setLogs(res.data || [])
      })
      .catch(() => {
        if (active) setLogs([])
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <Card>
      <div className="flex items-center gap-2 text-2xl font-bold tracking-tight text-ink">
        <ShieldCheck className="h-5 w-5 text-accent" />
        <span>Organization Audit Logs</span>
      </div>
      <CardDescription>
        Tenant-scoped activity trail accessible strictly to Admin and Reviewer roles.
      </CardDescription>

      {loading ? (
        <p className="mt-6 text-sm text-ink-muted">Loading audit logs...</p>
      ) : (
        <div className="mt-6 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-canvas/70 text-xs uppercase tracking-wide text-ink-muted">
              <tr>
                <th className="py-2.5 pl-3 pr-4">Action</th>
                <th className="py-2.5 pr-4">Resource</th>
                <th className="py-2.5 pr-4">Actor ID</th>
                <th className="py-2.5 pr-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((entry) => (
                <tr key={entry.id} className="hover:bg-blue-50/30">
                  <td className="py-2.5 pl-3 pr-4 font-mono font-medium text-accent">
                    {entry.action}
                  </td>
                  <td className="py-2.5 pr-4 text-ink">
                    {entry.resource_type} ({entry.resource_id.slice(-6)})
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-ink-muted">
                    {entry.actor_id.slice(-6)}
                  </td>
                  <td className="py-2.5 pr-3 text-ink-muted">
                    {new Date(entry.timestamp).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}
