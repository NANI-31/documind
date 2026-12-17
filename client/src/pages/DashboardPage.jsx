import { CheckCircle2, Database, HardDrive, UserPlus, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSelector } from 'react-redux'
import { Link } from 'react-router'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardTitle } from '@/components/ui/Card'
import { Select } from '@/components/ui/Select'
import { ROLES } from '@/config/constants'
import { apiClient } from '@/lib/apiClient'

const ROLE_OPTIONS = [
  { value: ROLES.REVIEWER, label: 'Reviewer (can approve findings & audit)' },
  { value: ROLES.MEMBER, label: 'Member (upload & ask Q&A)' },
  { value: ROLES.ADMIN, label: 'Admin (full organization control)' },
]

export default function DashboardPage() {
  const { user, organization } = useSelector((state) => state.auth)
  const [health, setHealth] = useState(null)
  const [members, setMembers] = useState([])
  const [memberForm, setMemberForm] = useState({
    name: '',
    email: '',
    password: '',
    role: ROLES.REVIEWER,
  })
  const [memberMessage, setMemberMessage] = useState('')
  const [memberError, setMemberError] = useState('')

  const canViewMembers = user?.role === ROLES.ADMIN || user?.role === ROLES.REVIEWER
  const isAdmin = user?.role === ROLES.ADMIN

  useEffect(() => {
    let active = true
    apiClient
      .get('/health')
      .then((res) => {
        if (active) setHealth(res.data)
      })
      .catch(() => {
        if (active) setHealth({ database_status: 'offline' })
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!canViewMembers) return undefined
    let active = true
    apiClient
      .get('/auth/members')
      .then((res) => {
        if (active) setMembers(res.data || [])
      })
      .catch(() => {
        if (active) setMembers([])
      })
    return () => {
      active = false
    }
  }, [canViewMembers])

  const handleAddMember = async (event) => {
    event.preventDefault()
    setMemberMessage('')
    setMemberError('')
    try {
      const created = await apiClient.post('/auth/members', memberForm)
      setMemberMessage(`Added ${memberForm.email} as ${memberForm.role}.`)
      setMemberForm({ name: '', email: '', password: '', role: ROLES.REVIEWER })
      setMembers((prev) => [created.data, ...prev])
    } catch (err) {
      setMemberError(err.response?.data?.detail || 'Failed to add member.')
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-accent">
              Tenant Workspace
            </p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink">
              {organization?.name}
            </h1>
            <p className="mt-1 text-sm text-ink-muted">
              Tenant ID: <span className="font-mono text-ink">{organization?.id}</span> · Signed in as{' '}
              <span className="font-semibold text-ink">{user?.role}</span>
            </p>
          </div>

          <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-canvas px-3 py-1.5 text-sm">
            <Database className="h-3.5 w-3.5 text-success" />
            <span className="text-ink-muted">MongoDB:</span>
            <span className="font-semibold capitalize text-ink">
              {health?.database_status || 'checking...'}
            </span>
          </div>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-canvas p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">
              Auth &amp; Tenant Isolation
            </p>
            <div className="mt-2 flex items-center gap-2 text-base font-semibold text-success">
              <CheckCircle2 className="h-4 w-4" />
              <span>JWT &amp; RBAC Active</span>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-canvas p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">
              Document Storage &amp; Upload
            </p>
            <div className="mt-2 flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-base font-semibold text-success">
                <HardDrive className="h-4 w-4" />
                <span>
                  {health?.storage_mode === 'r2' ? 'Cloudflare R2 Ready' : 'Local Dev Storage'}
                </span>
              </span>
              <Link to="/documents" className="text-sm font-semibold text-accent hover:underline">
                Open Library →
              </Link>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-canvas p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">
              Grounded RAG &amp; Extraction
            </p>
            <div className="mt-2 flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-base font-semibold text-success">
                <CheckCircle2 className="h-4 w-4" />
                <span>MMR + Instructor Ready</span>
              </span>
              <Link to="/compare" className="text-sm font-semibold text-accent hover:underline">
                Compare →
              </Link>
            </div>
          </div>
        </div>
      </Card>

      {canViewMembers ? (
        <section className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-accent" />
              <CardTitle>Organization Members ({members.length})</CardTitle>
            </div>

            <div className="mt-4 divide-y divide-slate-100">
              {members.map((member) => (
                <div key={member.id} className="flex items-center justify-between py-3">
                  <div>
                    <p className="text-sm font-semibold text-ink">{member.name}</p>
                    <p className="text-sm text-ink-muted">{member.email}</p>
                  </div>
                  <Badge variant="accent">{member.role}</Badge>
                </div>
              ))}
            </div>
          </Card>

          {isAdmin ? (
            <Card className="lg:col-span-5">
              <div className="flex items-center gap-2">
                <UserPlus className="h-4 w-4 text-accent" />
                <CardTitle>Add Team Member</CardTitle>
              </div>

              {memberError ? (
                <p className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm font-medium text-rose-700">
                  {memberError}
                </p>
              ) : null}
              {memberMessage ? (
                <p className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-700">
                  {memberMessage}
                </p>
              ) : null}

              <form onSubmit={handleAddMember} className="mt-4 space-y-3">
                <input
                  type="text"
                  required
                  minLength={2}
                  placeholder="Full name"
                  value={memberForm.name}
                  onChange={(e) => setMemberForm((prev) => ({ ...prev, name: e.target.value }))}
                  className="w-full rounded-lg border border-slate-200 bg-surface px-3 py-2 text-sm text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
                />
                <input
                  type="email"
                  required
                  placeholder="member@company.com"
                  value={memberForm.email}
                  onChange={(e) => setMemberForm((prev) => ({ ...prev, email: e.target.value }))}
                  className="w-full rounded-lg border border-slate-200 bg-surface px-3 py-2 text-sm text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
                />
                <input
                  type="password"
                  required
                  minLength={8}
                  placeholder="Temporary password (min 8 chars)"
                  value={memberForm.password}
                  onChange={(e) => setMemberForm((prev) => ({ ...prev, password: e.target.value }))}
                  className="w-full rounded-lg border border-slate-200 bg-surface px-3 py-2 text-sm text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
                />

                <Select
                  value={memberForm.role}
                  onValueChange={(nextRole) => setMemberForm((prev) => ({ ...prev, role: nextRole }))}
                  options={ROLE_OPTIONS}
                  ariaLabel="Member role"
                  className="py-2 text-sm"
                />

                <Button type="submit" size="lg" className="w-full">
                  Create Member
                </Button>
              </form>
            </Card>
          ) : null}
        </section>
      ) : null}
    </div>
  )
}
