import logging

import stripe
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.db.session import SessionLocal
from app.db.tenant import Workspace

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/stripe")
async def stripe_webhook(request: Request):
    if not settings.stripe_webhook_secret or not settings.stripe_secret_key:
        raise HTTPException(status_code=503, detail="Stripe not configured")

    payload = await request.body()
    sig = request.headers.get("stripe-signature")
    if not sig:
        raise HTTPException(status_code=400, detail="Missing stripe-signature")

    stripe.api_key = settings.stripe_secret_key
    try:
        event = stripe.Webhook.construct_event(payload, sig, settings.stripe_webhook_secret)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid payload") from exc
    except stripe.error.SignatureVerificationError as exc:
        raise HTTPException(status_code=400, detail="Invalid signature") from exc

    db = SessionLocal()
    try:
        if event["type"] == "checkout.session.completed":
            session = event["data"]["object"]
            workspace_id = session.get("metadata", {}).get("workspace_id")
            subscription_id = session.get("subscription")
            if workspace_id:
                workspace = db.get(Workspace, workspace_id)
                if workspace:
                    workspace.plan = "pro"
                    workspace.stripe_subscription_id = subscription_id
                    db.commit()

        elif event["type"] == "customer.subscription.deleted":
            subscription = event["data"]["object"]
            sub_id = subscription.get("id")
            workspace = (
                db.query(Workspace).filter(Workspace.stripe_subscription_id == sub_id).first()
            )
            if workspace:
                workspace.plan = "free"
                workspace.stripe_subscription_id = None
                db.commit()
    finally:
        db.close()

    return {"received": True}
