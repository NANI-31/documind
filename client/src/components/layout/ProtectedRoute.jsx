import { useSelector } from 'react-redux'
import { Navigate, Outlet, useLocation } from 'react-router'

export function ProtectedRoute({ children, allowedRoles = null }) {
  const { user, accessToken } = useSelector((state) => state.auth)
  const location = useLocation()

  if (!user || !accessToken) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />
  }

  return children || <Outlet />
}
