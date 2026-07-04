import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'

export default function SettingsPage() {
  const { session } = useAuth()
  const billing = useQuery({ queryKey: ['billing'], queryFn: api.getBillingStatus })

  async function upgrade() {
    const { checkout_url } = await api.createCheckout()
    window.location.href = checkout_url
  }

  return (
    <div className="min-h-screen px-6 py-12 sm:px-10">
      <div className="mx-auto max-w-2xl">
        <Link to="/dashboard" className="font-sans text-sm text-ink-muted hover:text-navy">
          ← Back to dashboard
        </Link>
        <h1 className="mt-6 font-display text-3xl text-navy">Settings</h1>

        <section className="mt-8 rounded-sm border border-hairline bg-cream/80 p-6">
          <h2 className="font-display text-xl text-ink">Workspace</h2>
          <p className="mt-2 font-sans text-sm text-ink-muted">{session?.user?.workspace_name}</p>
          <p className="font-sans text-sm text-ink-muted">Signed in as @{session?.user?.login}</p>
        </section>

        <section className="mt-6 rounded-sm border border-hairline bg-cream/80 p-6">
          <h2 className="font-display text-xl text-ink">Billing</h2>
          <p className="mt-2 font-sans text-sm capitalize text-ink-muted">
            Plan: {billing.data?.plan ?? '…'}
          </p>
          {billing.data?.monthly_limit != null && (
            <p className="font-sans text-sm text-ink-muted">
              Analyses this month: {billing.data.analyses_this_month} / {billing.data.monthly_limit}
            </p>
          )}
          {session?.user?.workspace_plan === 'free' && (
            <button
              type="button"
              onClick={() => void upgrade()}
              className="mt-4 rounded-sm bg-brass px-4 py-2 font-sans text-sm text-ivory"
            >
              Upgrade to Pro
            </button>
          )}
        </section>
      </div>
    </div>
  )
}
