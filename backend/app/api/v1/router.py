from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.deps import AuthContext, get_optional_auth
from app.config import settings
from app.db.session import AuditLog, CITriage, FlakyTestFlag, PullRequestRisk, get_db
from app.schemas.results import (
    AuditLogListOut,
    AuditLogOut,
    CITriageListOut,
    CITriageOut,
    FlakyTestListOut,
    FlakyTestOut,
    MetricsSummaryOut,
    MetricsTrendOut,
    PullRequestRiskOut,
    TrendPoint,
)

router = APIRouter(prefix="/v1", tags=["results"])


def get_api_context(ctx: AuthContext | None = Depends(get_optional_auth)) -> AuthContext | None:
    if settings.saas_mode and not ctx:
        raise HTTPException(status_code=401, detail="Authentication required")
    return ctx


def _scoped(query, model, ctx: AuthContext | None):
    if ctx:
        return query.filter(model.workspace_id == ctx.workspace.id)
    return query


def _minutes_ago(reported_at: datetime) -> int:
    now = datetime.now(timezone.utc)
    if reported_at.tzinfo is None:
        reported_at = reported_at.replace(tzinfo=timezone.utc)
    return max(0, int((now - reported_at).total_seconds() // 60))


@router.get("/pulls", response_model=list[PullRequestRiskOut])
def list_pulls(db: Session = Depends(get_db), ctx: AuthContext | None = Depends(get_api_context)):
    rows = _scoped(db.query(PullRequestRisk), PullRequestRisk, ctx).order_by(
        PullRequestRisk.risk_score.desc()
    ).all()
    return rows


@router.get("/pulls/{pull_id}/risk", response_model=PullRequestRiskOut)
def get_pull_risk(pull_id: str, db: Session = Depends(get_db), ctx: AuthContext | None = Depends(get_api_context)):
    row = db.get(PullRequestRisk, pull_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Pull request {pull_id} not found")
    if ctx and row.workspace_id and row.workspace_id != ctx.workspace.id:
        raise HTTPException(status_code=404, detail=f"Pull request {pull_id} not found")
    return row


@router.get("/tests/flaky", response_model=FlakyTestListOut)
def list_flaky_tests(db: Session = Depends(get_db), ctx: AuthContext | None = Depends(get_api_context)):
    rows = _scoped(db.query(FlakyTestFlag), FlakyTestFlag, ctx).order_by(
        FlakyTestFlag.confidence.desc()
    ).all()
    return FlakyTestListOut(tests=[FlakyTestOut.model_validate(r) for r in rows])


@router.get("/ci-runs/triage", response_model=CITriageListOut)
def list_ci_triage(db: Session = Depends(get_db), ctx: AuthContext | None = Depends(get_api_context)):
    rows = _scoped(db.query(CITriage), CITriage, ctx).order_by(CITriage.reported_at.desc()).all()
    items = [
        CITriageOut(
            id=r.id,
            run=r.run,
            commit=r.commit,
            classification=r.classification,
            summary=r.summary,
            minutes_ago=_minutes_ago(r.reported_at),
        )
        for r in rows
    ]
    return CITriageListOut(items=items)


@router.get("/ci-runs/{run_id}/triage", response_model=CITriageOut)
def get_ci_triage(run_id: str, db: Session = Depends(get_db), ctx: AuthContext | None = Depends(get_api_context)):
    row = db.get(CITriage, run_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"CI run {run_id} not found")
    if ctx and row.workspace_id and row.workspace_id != ctx.workspace.id:
        raise HTTPException(status_code=404, detail=f"CI run {run_id} not found")
    return CITriageOut(
        id=row.id,
        run=row.run,
        commit=row.commit,
        classification=row.classification,
        summary=row.summary,
        minutes_ago=_minutes_ago(row.reported_at),
    )


@router.get("/metrics/summary", response_model=MetricsSummaryOut)
def get_metrics_summary(db: Session = Depends(get_db), ctx: AuthContext | None = Depends(get_api_context)):
    pr_q = _scoped(db.query(PullRequestRisk), PullRequestRisk, ctx)
    avg_risk = pr_q.with_entities(func.avg(PullRequestRisk.risk_score)).scalar() or 0
    high_risk = pr_q.filter(PullRequestRisk.risk_score >= 70).count()
    flaky_count = _scoped(db.query(FlakyTestFlag), FlakyTestFlag, ctx).count()

    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    triaged_today = (
        _scoped(db.query(CITriage), CITriage, ctx).filter(CITriage.reported_at >= start_of_day).count()
    )

    return MetricsSummaryOut(
        average_risk=round(float(avg_risk), 1),
        high_risk_open_prs=high_risk,
        flaky_tests_watched=flaky_count,
        triaged_today=triaged_today,
    )


@router.get("/metrics/trends", response_model=MetricsTrendOut)
def get_metrics_trends(db: Session = Depends(get_db), ctx: AuthContext | None = Depends(get_api_context)):
    now = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    points: list[TrendPoint] = []

    for day_offset in range(29, -1, -1):
        day_start = now - timedelta(days=day_offset)
        day_end = day_start + timedelta(days=1)
        label = day_start.strftime("%Y-%m-%d")

        prs = (
            _scoped(db.query(PullRequestRisk), PullRequestRisk, ctx)
            .filter(PullRequestRisk.created_at >= day_start, PullRequestRisk.created_at < day_end)
            .all()
        )
        avg_risk = round(sum(p.risk_score for p in prs) / len(prs), 1) if prs else 0.0

        flaky = (
            _scoped(db.query(FlakyTestFlag), FlakyTestFlag, ctx)
            .filter(FlakyTestFlag.created_at >= day_start, FlakyTestFlag.created_at < day_end)
            .count()
        )
        triage = (
            _scoped(db.query(CITriage), CITriage, ctx)
            .filter(CITriage.reported_at >= day_start, CITriage.reported_at < day_end)
            .count()
        )

        points.append(
            TrendPoint(
                date=label,
                average_risk=avg_risk,
                flaky_flags=flaky,
                triage_count=triage,
            )
        )

    return MetricsTrendOut(points=points)


@router.get("/audit", response_model=AuditLogListOut)
def list_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    ctx: AuthContext | None = Depends(get_api_context),
):
    limit = min(max(limit, 1), 200)
    rows = (
        _scoped(db.query(AuditLog), AuditLog, ctx).order_by(AuditLog.created_at.desc()).limit(limit).all()
    )
    return AuditLogListOut(
        items=[
            AuditLogOut(
                id=r.id,
                analysis_type=r.analysis_type,
                subject_id=r.subject_id,
                model_provider=r.model_provider,
                model_name=r.model_name,
                output=r.output[:500],
                action_taken=r.action_taken,
                created_at=r.created_at,
            )
            for r in rows
        ]
    )
