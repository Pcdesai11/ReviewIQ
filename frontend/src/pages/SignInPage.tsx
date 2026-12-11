import { API_BASE } from '../api/client'

export default function SignInPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-6">
      <div className="max-w-md rounded-sm border border-hairline bg-cream/90 p-10 text-center shadow-sm">
        <h1 className="font-display text-3xl text-navy">Sign in to ReviewIQ</h1>
        <p className="mt-4 font-sans text-sm leading-relaxed text-ink-muted">
          Connect your GitHub account to analyze pull requests and triage CI failures for your
          repositories.
        </p>
        <a
          href={`${API_BASE}/auth/github/login`}
          className="mt-8 inline-block rounded-sm bg-navy px-6 py-3 font-sans text-sm text-ivory transition-opacity hover:opacity-90"
        >
          Continue with GitHub
        </a>
      </div>
    </div>
  )
}
