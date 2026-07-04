# ReviewIQ SaaS Roadmap

Turn ReviewIQ from a single-tenant deployment into a multi-tenant SaaS product.

## Current state (v0.2)

- Single shared dashboard, no login
- Manual GitHub PAT + per-repo webhooks
- One global LLM key on the host
- All customers would share one Postgres if pointed at the same API

## Target state (v1 SaaS)

- **Sign in with GitHub** → personal account + workspace
- **Install GitHub App** → automatic webhooks, no PAT for customers
- **Tenant-scoped data** → each workspace sees only its repos/analysis
- **Stripe billing** → Free + Pro plans with usage limits
- **Self-serve onboarding** → landing → login → install → dashboard

## Architecture

```
User → Frontend (Vercel) → Auth cookie → API (Render)
GitHub App webhooks → API → Redis queue → Worker → Postgres (workspace_id on all rows)
Stripe webhooks → API → update subscription on workspace
```

## Phase 1 — MVP SaaS (implemented in this branch)

| Item | Status |
|------|--------|
| `users`, `workspaces`, `workspace_members`, `github_installations` tables | Done |
| `workspace_id` on analysis tables | Done |
| GitHub OAuth login + JWT session cookie | Done |
| GitHub App webhook + installation token for API calls | Done |
| Protected `/v1/*` when `SAAS_MODE=true` | Done |
| Frontend sign-in, onboarding, protected dashboard | Done |
| Legacy PAT webhook still works when `SAAS_MODE=false` | Done |

### Env vars (Phase 1)

| Variable | Description |
|----------|-------------|
| `SAAS_MODE` | `true` to require auth on API |
| `SESSION_SECRET` | Random string for JWT signing |
| `FRONTEND_URL` | Vercel URL for OAuth redirects |
| `GITHUB_APP_ID` | GitHub App ID |
| `GITHUB_APP_PRIVATE_KEY` | PEM private key (`\n` for newlines) |
| `GITHUB_APP_WEBHOOK_SECRET` | Webhook secret (or reuse `GITHUB_WEBHOOK_SECRET`) |
| `GITHUB_OAUTH_CLIENT_ID` | From GitHub App / OAuth app |
| `GITHUB_OAUTH_CLIENT_SECRET` | OAuth client secret |

### GitHub App setup

1. GitHub → **Settings → Developer settings → GitHub Apps → New**
2. **Webhook URL:** `https://<api>/webhooks/github`
3. **Permissions:** Pull requests (R/W), Actions (R), Contents (R), Metadata (R)
4. **Events:** Pull request, Workflow run, Installation, Installation repositories
5. **Callback URL:** `https://<api>/auth/github/callback`
6. Generate a private key; copy App ID and Client ID/Secret

## Phase 2 — Billing

| Item | Status |
|------|--------|
| `subscriptions` on workspace (plan, Stripe IDs) | Done |
| `POST /v1/billing/checkout` | Done |
| `POST /webhooks/stripe` | Done |
| Usage limits (analyses/month on Free) | Planned |
| Settings → billing UI | Done (basic) |

### Env vars (Phase 2)

| Variable | Description |
|----------|-------------|
| `STRIPE_SECRET_KEY` | Stripe secret key |
| `STRIPE_WEBHOOK_SECRET` | Stripe webhook signing secret |
| `STRIPE_PRICE_ID_PRO` | Price ID for Pro plan |

## Phase 3 — Growth (future)

- [ ] Team invites + roles (admin, member)
- [ ] Slack / Teams notifications for high-risk PRs
- [ ] GitLab + Azure DevOps adapters
- [ ] BYOK LLM key per workspace
- [ ] Public API keys for integrations
- [ ] Per-team risk threshold calibration

## Local dev (SaaS mode)

```powershell
# backend/.env
SAAS_MODE=true
SESSION_SECRET=dev-secret-change-in-prod
FRONTEND_URL=http://localhost:5173
GITHUB_APP_ID=...
GITHUB_APP_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\n..."
GITHUB_OAUTH_CLIENT_ID=...
GITHUB_OAUTH_CLIENT_SECRET=...
```

```powershell
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8001
```

Frontend: set `VITE_API_URL=http://127.0.0.1:8001` and `VITE_SAAS_MODE=true`.

## Migration from single-tenant

Existing rows without `workspace_id` remain visible only when `SAAS_MODE=false`.
For production cutover: enable SaaS mode after users install the GitHub App and re-sync data.
