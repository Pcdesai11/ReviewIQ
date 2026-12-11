import logging

from app.metrics.prometheus import EVENTS_PROCESSED
from app.queue.events import EventType, QueueEvent
from app.services.diff_risk import analyze_pull_request
from app.services.flakiness import record_test_outcomes
from app.services.triage import analyze_workflow_run
from app.db import tenant as _tenant  # noqa: F401 — register workspaces table on Base.metadata
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


def handle_event(event: QueueEvent) -> None:
    db = SessionLocal()
    try:
        kwargs = {
            "workspace_id": event.workspace_id,
            "installation_id": event.installation_id,
        }
        if event.type in (EventType.PR_OPENED, EventType.PR_SYNC):
            analyze_pull_request(db, event.payload, **kwargs)
        elif event.type == EventType.WORKFLOW_RUN:
            analyze_workflow_run(db, event.payload, **kwargs)
            record_test_outcomes(db, event.payload, workspace_id=event.workspace_id)
        EVENTS_PROCESSED.labels(event_type=event.type.value).inc()
    except Exception:
        logger.exception("Failed to process event %s", event.type)
        db.rollback()
        raise
    finally:
        db.close()
