import { Loader2 } from 'lucide-react'
import { lazy, Suspense, useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { Navigate, Route, Routes } from 'react-router'
import { AppShell } from '@/components/layout/AppShell'
import { ProtectedRoute } from '@/components/layout/ProtectedRoute'
import { ROLES } from '@/config/constants'
import { registerUnauthorizedHandler } from '@/lib/apiClient'
import { fetchCurrentSession, forceLogout } from '@/store/slices/authSlice'

const AuditLogsPage = lazy(() => import('@/pages/AuditLogsPage'))
const CompareVersionsPage = lazy(() => import('@/pages/CompareVersionsPage'))
const DashboardPage = lazy(() => import('@/pages/DashboardPage'))
const DocumentsPage = lazy(() => import('@/pages/DocumentsPage'))
const DocumentWorkspacePage = lazy(() => import('@/pages/DocumentWorkspacePage'))
const LoginPage = lazy(() => import('@/pages/LoginPage'))
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage'))
const RegisterOrgPage = lazy(() => import('@/pages/RegisterOrgPage'))

function PageLoader() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center bg-canvas text-sm text-ink-muted">
      <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-surface px-4 py-2 shadow-2xs">
        <Loader2 className="h-4 w-4 animate-spin text-accent" />
        <span className="font-medium">Loading workspace...</span>
      </div>
    </div>
  )
}

export default function App() {
  const dispatch = useDispatch()
  const { accessToken } = useSelector((state) => state.auth)

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      dispatch(forceLogout())
    })
  }, [dispatch])

  useEffect(() => {
    if (accessToken) {
      dispatch(fetchCurrentSession())
    }
  }, [accessToken, dispatch])

  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterOrgPage />} />

        <Route element={<ProtectedRoute />}>
          <Route element={<AppShell />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/documents" element={<DocumentsPage />} />
            <Route path="/documents/:documentId" element={<DocumentWorkspacePage />} />
            <Route path="/compare" element={<CompareVersionsPage />} />

            <Route element={<ProtectedRoute allowedRoles={[ROLES.ADMIN, ROLES.REVIEWER]} />}>
              <Route path="/audit-logs" element={<AuditLogsPage />} />
            </Route>

            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>

        <Route path="/" element={<Navigate to={accessToken ? '/dashboard' : '/login'} replace />} />
      </Routes>
    </Suspense>
  )
}
