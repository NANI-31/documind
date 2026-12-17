import {
  Building2,
  FileText,
  FolderOpen,
  GitCompareArrows,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { WarmupBanner } from '@/components/common/WarmupBanner'
import { ROLES } from '@/config/constants'
import { cn } from '@/lib/cn'
import { logoutUser } from '@/store/slices/authSlice'

export function AppShell({ children }) {
  const dispatch = useDispatch()
  const navigate = useNavigate()
  const { user, organization } = useSelector((state) => state.auth)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const handleLogout = async () => {
    setMobileMenuOpen(false)
    await dispatch(logoutUser())
    navigate('/login', { replace: true })
  }

  const canAudit = user?.role === ROLES.ADMIN || user?.role === ROLES.REVIEWER
  const workspaceItems = [
    { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
    { to: '/documents', label: 'Documents', icon: FolderOpen },
    { to: '/compare', label: 'Compare Clauses', icon: GitCompareArrows },
  ]
  const governanceItems = canAudit
    ? [{ to: '/audit-logs', label: 'Audit Logs', icon: ShieldCheck }]
    : []

  const initials = (user?.name || 'U')
    .split(' ')
    .map((p) => p[0])
    .slice(0, 2)
    .join('')
    .toUpperCase()

  const renderNavLinks = (onSelect) => (
    <div className="space-y-6">
      <div>
        <p className="px-3 text-[11px] font-semibold uppercase tracking-widest text-slate-400">
          Workspace
        </p>
        <div className="mt-2 space-y-1">
          {workspaceItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onSelect}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-2.5 rounded-r-lg border-l-2 px-3 py-2 text-sm font-medium transition',
                    isActive
                      ? 'border-blue-400 bg-navy-light text-white'
                      : 'border-transparent text-slate-300 hover:bg-navy-light/60 hover:text-white',
                  )
                }
              >
                <Icon className="h-4 w-4 text-blue-400" />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </div>
      </div>

      {governanceItems.length > 0 ? (
        <div>
          <p className="px-3 text-[11px] font-semibold uppercase tracking-widest text-slate-400">
            Governance
          </p>
          <div className="mt-2 space-y-1">
            {governanceItems.map((item) => {
              const Icon = item.icon
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={onSelect}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-2.5 rounded-r-lg border-l-2 px-3 py-2 text-sm font-medium transition',
                      isActive
                        ? 'border-blue-400 bg-navy-light text-white'
                        : 'border-transparent text-slate-300 hover:bg-navy-light/60 hover:text-white',
                    )
                  }
                >
                  <Icon className="h-4 w-4 text-blue-400" />
                  <span>{item.label}</span>
                </NavLink>
              )
            })}
          </div>
        </div>
      ) : null}
    </div>
  )

  const renderSidebarBody = (onSelect) => (
    <>
      <div className="flex h-14 items-center gap-2.5 border-b border-white/10 px-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-500 text-white shadow-sm">
          <FileText className="h-4 w-4" />
        </div>
        <div>
          <span className="text-base font-bold tracking-tight text-white">DocuMind</span>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-blue-300">
            Enterprise AI
          </p>
        </div>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-3 py-5">
        {renderNavLinks(onSelect)}
      </nav>

      <div className="border-t border-white/10 p-4">
        {organization ? (
          <div className="mb-3 flex items-center gap-2 rounded-lg bg-navy-light/80 px-2.5 py-2 text-xs text-slate-200">
            <Building2 className="h-3.5 w-3.5 shrink-0 text-blue-400" />
            <span className="truncate font-medium">{organization.name}</span>
          </div>
        ) : null}

        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-500/20 text-xs font-bold text-blue-300">
              {initials}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-white">{user?.name}</p>
              <p className="text-[11px] uppercase tracking-wide text-slate-400">{user?.role}</p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
            className="cursor-pointer rounded-lg p-1.5 text-slate-400 transition hover:bg-navy-light hover:text-white"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </>
  )

  return (
    <div className="h-screen overflow-hidden bg-canvas text-ink">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 flex-col bg-navy text-white lg:flex">
        {renderSidebarBody()}
      </aside>

      {mobileMenuOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            onClick={() => setMobileMenuOpen(false)}
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs"
          />
          <aside className="fixed inset-y-0 left-0 flex w-64 flex-col bg-navy text-white shadow-2xl">
            {renderSidebarBody(() => setMobileMenuOpen(false))}
          </aside>
        </div>
      ) : null}

      <button
        type="button"
        aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
        onClick={() => setMobileMenuOpen((prev) => !prev)}
        className="fixed bottom-5 right-5 z-50 flex h-11 w-11 cursor-pointer items-center justify-center rounded-full bg-navy text-white shadow-lg transition hover:bg-navy-light lg:hidden"
      >
        {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
      </button>

      <div className="flex h-full flex-col overflow-hidden lg:pl-60">
        <WarmupBanner />

        <div className="custom-scrollbar stable-scrollbar flex-1 overflow-y-auto overflow-x-hidden">
          <main className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6">
            {children || <Outlet />}
          </main>
        </div>
      </div>
    </div>
  )
}
