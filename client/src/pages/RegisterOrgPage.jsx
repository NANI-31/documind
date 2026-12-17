import { Building2, CheckCircle2, FileText, Lock, ShieldCheck, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { Link, Navigate, useNavigate } from 'react-router'
import { Button } from '@/components/ui/Button'
import { clearAuthError, registerOrg } from '@/store/slices/authSlice'

export default function RegisterOrgPage() {
  const dispatch = useDispatch()
  const navigate = useNavigate()
  const { user, accessToken, status, error } = useSelector((state) => state.auth)
  const [form, setForm] = useState({
    name: '',
    email: '',
    password: '',
    organization_name: '',
  })

  if (user && accessToken) {
    return <Navigate to="/dashboard" replace />
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    const result = await dispatch(registerOrg(form))
    if (registerOrg.fulfilled.match(result)) {
      navigate('/dashboard', { replace: true })
    }
  }

  return (
    <div className="grid min-h-screen bg-canvas lg:grid-cols-12">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-navy p-10 text-white lg:col-span-5 lg:flex">
        <div className="absolute -right-24 -top-24 h-72 w-72 rounded-full bg-blue-500/20 blur-3xl" />

        <div className="relative flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-500 text-white">
            <FileText className="h-5 w-5" />
          </div>
          <div>
            <span className="text-base font-bold tracking-tight">DocuMind</span>
            <p className="text-[10px] font-semibold uppercase tracking-widest text-blue-300">
              Enterprise AI
            </p>
          </div>
        </div>

        <div className="relative space-y-6">
          <h2 className="text-3xl font-bold leading-tight tracking-tight">
            Launch a dedicated AI document tenant in seconds.
          </h2>
          <p className="text-sm leading-relaxed text-slate-300">
            Provision an isolated organization workspace with Cloudflare R2 storage, role-based
            reviews, and side-by-side clause comparison.
          </p>

          <div className="space-y-3 pt-2 text-sm text-slate-200">
            <div className="flex items-center gap-2.5">
              <Building2 className="h-4 w-4 text-blue-400" />
              <span>Organization-scoped documents &amp; vector index</span>
            </div>
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="h-4 w-4 text-blue-400" />
              <span>Admin, Reviewer &amp; Member role controls</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 text-blue-400" />
              <span>Schema-validated finding extraction + audit trail</span>
            </div>
          </div>
        </div>

        <div className="relative flex items-center gap-2 border-t border-white/10 pt-5 text-xs text-slate-400">
          <Lock className="h-3.5 w-3.5 text-blue-400" />
          <span>Your first user automatically receives Admin privileges</span>
        </div>
      </aside>

      <main className="flex items-center justify-center px-4 py-12 lg:col-span-7">
        <div className="w-full max-w-md rounded-xl border border-slate-200 bg-surface p-8 shadow-sm">
          <div className="flex items-center gap-2 text-accent lg:hidden">
            <Building2 className="h-5 w-5" />
            <span className="text-sm font-bold uppercase tracking-wider">New Organization</span>
          </div>

          <h1 className="mt-2 text-2xl font-bold tracking-tight text-ink lg:mt-0">
            Create your DocuMind tenant
          </h1>
          <p className="mt-1.5 text-sm text-ink-muted">
            Set up your organization admin account with isolated document storage.
          </p>

          {error ? (
            <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm font-medium text-rose-700">
              {error}
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <label className="block space-y-1.5 text-sm font-semibold text-ink">
              <span>Organization Name</span>
              <input
                type="text"
                required
                minLength={2}
                value={form.organization_name}
                onChange={(e) => {
                  if (error) dispatch(clearAuthError())
                  setForm((prev) => ({ ...prev, organization_name: e.target.value }))
                }}
                placeholder="Acme Legal Ops"
                className="w-full rounded-lg border border-slate-200 bg-surface px-3.5 py-2.5 text-sm font-normal text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
              />
            </label>

            <label className="block space-y-1.5 text-sm font-semibold text-ink">
              <span>Your Full Name</span>
              <input
                type="text"
                required
                minLength={2}
                value={form.name}
                onChange={(e) => {
                  if (error) dispatch(clearAuthError())
                  setForm((prev) => ({ ...prev, name: e.target.value }))
                }}
                placeholder="Siva Chundu"
                className="w-full rounded-lg border border-slate-200 bg-surface px-3.5 py-2.5 text-sm font-normal text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
              />
            </label>

            <label className="block space-y-1.5 text-sm font-semibold text-ink">
              <span>Work Email</span>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => {
                  if (error) dispatch(clearAuthError())
                  setForm((prev) => ({ ...prev, email: e.target.value }))
                }}
                placeholder="siva@acme.ai"
                className="w-full rounded-lg border border-slate-200 bg-surface px-3.5 py-2.5 text-sm font-normal text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
              />
            </label>

            <label className="block space-y-1.5 text-sm font-semibold text-ink">
              <span>Password (min 8 chars)</span>
              <input
                type="password"
                required
                minLength={8}
                value={form.password}
                onChange={(e) => {
                  if (error) dispatch(clearAuthError())
                  setForm((prev) => ({ ...prev, password: e.target.value }))
                }}
                placeholder="••••••••"
                className="w-full rounded-lg border border-slate-200 bg-surface px-3.5 py-2.5 text-sm font-normal text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
              />
            </label>

            <Button type="submit" size="lg" disabled={status === 'loading'} className="w-full">
              <UserPlus className="h-4 w-4" />
              <span>{status === 'loading' ? 'Creating workspace...' : 'Create Workspace'}</span>
            </Button>
          </form>

          <p className="mt-6 border-t border-slate-100 pt-5 text-center text-sm text-ink-muted">
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-accent hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  )
}
