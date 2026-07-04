import hashlib
import hmac
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.db.session import get_db
from app.metrics.prometheus import EVENTS_ENQUEUED, WEBHOOKS_RECEIVED
from app.queue import EventType, QueueEvent, enqueue
from app.services.tenant import resolve_workspace_for_installation, workspace_for_webhook_payload

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _enqueue(
    event_type: EventType,
    payload: dict[str, Any],
    *,
    workspace_id: str | None = None,
    installation_id: int | None = None,
) -> None:
    enqueue(
        QueueEvent(
            type=event_type,
            payload=payload,
            workspace_id=workspace_id,
            installation_id=installation_id,
        )
    )
    EVENTS_ENQUEUED.labels(event_type=event_type.value).inc()


def _parse_github_payload(body: bytes, content_type: str | None) -> dict[str, Any]:
    if not body:
        return {}
    if content_type and "application/x-www-form-urlencoded" in content_type:
        from urllib.parse import parse_qs

        parsed = parse_qs(body.decode("utf-8"))
        payload_parts = parsed.get("payload")
        if payload_parts:
            return json.loads(payload_parts[0])
    return json.loads(body)


def _verify_signature(body: bytes, signature: str | None) -> None:
    secret = settings.effective_github_webhook_secret
    if not secret:
        return
    if not signature:
        raise HTTPException(status_code=401, detail="Missing signature")
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")


@router.post("/github")
async def github_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
):
    body = await request.body()
    content_type = request.headers.get("content-type")
    _verify_signature(body, x_hub_signature_256)

    try:
        payload: dict[str, Any] = _parse_github_payload(body, content_type)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event_name = x_github_event or "unknown"
    WEBHOOKS_RECEIVED.labels(event=event_name).inc()
    action = payload.get("action")
    queued: list[str] = []

    if event_name == "installation":
        installation = payload.get("installation") or {}
        installation_id = installation.get("id")
        account = installation.get("account") or {}
        sender = payload.get("sender") or {}
        if action == "created" and installation_id:
            resolve_workspace_for_installation(
                db,
                installation_id=installation_id,
                account_login=account.get("login", "unknown"),
                account_type=account.get("type", "User"),
                sender_github_id=sender.get("id"),
            )
        elif action == "deleted" and installation_id:
            from app.db.tenant import GitHubInstallation

            row = (
                db.query(GitHubInstallation)
                .filter(GitHubInstallation.installation_id == installation_id)
                .first()
            )
            if row:
                row.active = False
                db.commit()

    workspace_id = workspace_for_webhook_payload(db, payload)
    installation_id = (payload.get("installation") or {}).get("id")

    if event_name == "pull_request" and action in ("opened", "synchronize", "reopened"):
        event_type = EventType.PR_OPENED if action == "opened" else EventType.PR_SYNC
        _enqueue(
            event_type,
            payload,
            workspace_id=workspace_id,
            installation_id=installation_id,
        )
        queued.append(event_type.value)

    elif event_name == "workflow_run" and action == "completed":
        _enqueue(
            EventType.WORKFLOW_RUN,
            payload,
            workspace_id=workspace_id,
            installation_id=installation_id,
        )
        queued.append(EventType.WORKFLOW_RUN.value)

    return {
        "accepted": True,
        "event": event_name,
        "action": action,
        "queued": queued,
        "workspace_id": workspace_id,
        "message": "Events enqueued for worker processing" if queued else "Event acknowledged (no action)",
    }
