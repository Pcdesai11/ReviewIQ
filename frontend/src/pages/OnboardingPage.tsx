import { useEffect } from 'react'
import { API_BASE } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { useNavigate } from 'react-router-dom'

export default function OnboardingPage() {
  const { session, refetch } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    const timer = setInterval(() => {
      void refetch()
    }, 5000)
    return () => clearInterval(timer)
  }, [refetch])

  useEffect(() => {
    if (session?.user?.has_github_installation) {
      navigate('/dashboard', { replace: true })
    }
  }, [session, navigate])

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-6">
      <div className="max-w-lg rounded-sm border border-hairline bg-cream/90 p-10 shadow-sm">
        <p className="font-sans text-xs uppercase tracking-[0.2em] text-ink-muted">Almost there</p>
        <h1 className="mt-2 font-display text-3xl text-navy">Install ReviewIQ on GitHub</h1>
        <p className="mt-4 font-sans text-sm leading-relaxed text-ink-muted">
          Hi {session?.user?.login ?? 'there'} — install the ReviewIQ GitHub App on the repositories
          you want analyzed. Webhooks and permissions are configured automatically.
        </p>
        <ol className="mt-6 space-y-2 text-left font-sans text-sm text-ink">
          <li>1. Click install below</li>
          <li>2. Choose your account or organization</li>
          <li>3. Select repositories (or all repos)</li>
          <li>4. Open a pull request to see your first risk score</li>
        </ol>
        <a
          href={`${API_BASE}/auth/github/install`}
          className="mt-8 inline-block rounded-sm bg-forest px-6 py-3 font-sans text-sm text-ivory transition-opacity hover:opacity-90"
        >
          Install GitHub App
        </a>
      </div>
    </div>
  )
}
