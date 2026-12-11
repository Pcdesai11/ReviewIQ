# ReviewIQ

AI-powered code review & CI triage. See [`# ReviewIQ.ini`](./#%20ReviewIQ.ini) for the full spec.

## Project layout

```
ReviewIQ/
├── backend/     # FastAPI Results API
├── frontend/    # React dashboard
└── docker-compose.yml
```

## Quick start

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python -m alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8001

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

- Dashboard: http://localhost:5173  
- API docs: http://127.0.0.1:8001/docs  

**Windows ARM:** `pip install -r requirements.txt` skips `cryptography` and `psycopg2-binary` (no prebuilt wheels). Use SQLite locally. Cloud Run (Linux) installs the full stack.

## Deploy backend on Google Cloud Run

One Cloud Run service runs the API, the worker, and Redis together (`backend/start.sh`).

1. Install the [Google Cloud SDK](https://cloud.google.com/sdk/docs/install) and sign in:

```powershell
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
```

2. From the repo root:

```powershell
.\deploy\gcp\deploy.ps1 -ProjectId YOUR_PROJECT_ID
```

3. Copy the service URL (for example `https://reviewiq-api-xxxxx-uc.a.run.app`).
4. In Cloud Run → **reviewiq-api** → **Edit & deploy** → **Variables**, add `LLM_API_KEY`, `GITHUB_TOKEN`, and `GITHUB_WEBHOOK_SECRET`.
5. In Vercel, set `VITE_API_URL` to that Cloud Run URL and redeploy.
6. GitHub webhook URL: `https://<cloud-run-url>/webhooks/github`

The default database is SQLite on the instance disk, so it resets when Cloud Run replaces the container. For durable data, create a Cloud SQL Postgres instance and set `DATABASE_URL` to its connection string.

Verify: `GET https://<cloud-run-url>/health` should return `{"status":"ok",...}`.
