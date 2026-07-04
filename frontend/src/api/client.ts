import type {
  AuditLogEntry,
  FlakyTest,
  MetricsTrend,
  PortfolioSummary,
  PullRequest,
  TriageItem,
} from './types'

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8001'

export type SessionUser = {
  user_id: string
  login: string
  name: string
  avatar_url: string
  workspace_id: string
  workspace_name: string
  workspace_plan: string
  has_github_installation: boolean
}

export type SessionInfo = {
  authenticated: boolean
  user: SessionUser | null
}

export type BillingStatus = {
  plan: string
  analyses_this_month: number
  monthly_limit: number | null
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    ...init,
    headers: {
      ...(init?.headers ?? {}),
    },
  })
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText)
    throw new Error(detail || `Request failed (${res.status})`)
  }
  return res.json() as Promise<T>
}

async function get<T>(path: string): Promise<T> {
  return request<T>(path)
}

export const api = {
  getSession: () => get<SessionInfo>('/auth/me'),
  getMetricsSummary: () => get<PortfolioSummary>('/v1/metrics/summary'),
  getMetricsTrends: () => get<MetricsTrend>('/v1/metrics/trends'),
  getPulls: () => get<PullRequest[]>('/v1/pulls'),
  getFlakyTests: () => get<{ tests: FlakyTest[] }>('/v1/tests/flaky').then((r) => r.tests),
  getTriageQueue: () => get<{ items: TriageItem[] }>('/v1/ci-runs/triage').then((r) => r.items),
  getAuditLogs: (limit = 20) =>
    get<{ items: AuditLogEntry[] }>(`/v1/audit?limit=${limit}`).then((r) => r.items),
  getBillingStatus: () => get<BillingStatus>('/v1/billing/status'),
  createCheckout: () => request<{ checkout_url: string }>('/v1/billing/checkout', { method: 'POST' }),
}

export { API_BASE }
