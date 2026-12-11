# Deploy ReviewIQ to Cloud Run (API + worker + Redis in one service).
# Requires: gcloud CLI, a GCP project with billing enabled.
#
#   gcloud auth login
#   gcloud config set project YOUR_PROJECT_ID
#   .\deploy\gcp\deploy.ps1

param(
    [string]$ProjectId = "",
    [string]$Region = "us-central1",
    [string]$Service = "reviewiq-api",
    [string]$CorsOrigins = "https://review-iq-ten.vercel.app"
)

$ErrorActionPreference = "Stop"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    Write-Error "gcloud is not installed. Install the Google Cloud SDK, then run: gcloud auth login"
}

if (-not $ProjectId) {
    $ProjectId = (gcloud config get-value project 2>$null).Trim()
}
if (-not $ProjectId -or $ProjectId -eq "(unset)") {
    Write-Error "Set a project: gcloud config set project YOUR_PROJECT_ID"
}

gcloud config set project $ProjectId | Out-Null
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project $ProjectId

$envPairs = @(
    "DEBUG=false",
    "REDIS_URL=redis://127.0.0.1:6379/0",
    "DATABASE_URL=sqlite:////tmp/reviewiq.db",
    "CORS_ORIGINS=$CorsOrigins",
    "FRONTEND_URL=$CorsOrigins"
)

gcloud run deploy $Service `
    --source "$repoRoot\backend" `
    --region $Region `
    --project $ProjectId `
    --allow-unauthenticated `
    --port 8080 `
    --memory 1Gi `
    --cpu 1 `
    --min-instances 1 `
    --no-cpu-throttling `
    --quiet `
    --set-env-vars ($envPairs -join ",")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Set VITE_API_URL on Vercel to the Cloud Run URL printed above, then redeploy the frontend."
Write-Host "GitHub webhook: https://<cloud-run-url>/webhooks/github"
Write-Host "Add LLM_API_KEY, GITHUB_TOKEN, and GITHUB_WEBHOOK_SECRET in Cloud Run -> Edit & deploy -> Variables."
