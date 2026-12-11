import { Navigate, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useAuth } from '../auth/AuthContext'

const SAAS_MODE = import.meta.env.VITE_SAAS_MODE === 'true'

export default function ProtectedRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading, session } = useAuth()
  const location = useLocation()

  if (!SAAS_MODE) {
    return children
  }

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center font-sans text-ink-muted">
        Loading…
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/sign-in" state={{ from: location.pathname }} replace />
  }

  if (location.pathname !== '/onboarding' && session?.user && !session.user.has_github_installation) {
    return <Navigate to="/onboarding" replace />
  }

  return children
}
