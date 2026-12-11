import logging

import stripe
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.deps import AuthContext, require_auth
from app.config import settings
from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/billing", tags=["billing"])


class CheckoutOut(BaseModel):
    checkout_url: str


class BillingStatusOut(BaseModel):
    plan: str
    analyses_this_month: int
    monthly_limit: int | None


@router.get("/status", response_model=BillingStatusOut)
def billing_status(ctx: AuthContext = Depends(require_auth)):
    limit = settings.free_plan_monthly_analyses if ctx.workspace.plan == "free" else None
    return BillingStatusOut(
        plan=ctx.workspace.plan,
        analyses_this_month=ctx.workspace.analyses_this_month,
        monthly_limit=limit,
    )


@router.post("/checkout", response_model=CheckoutOut)
def create_checkout(ctx: AuthContext = Depends(require_auth), db: Session = Depends(get_db)):
    if not settings.stripe_secret_key or not settings.stripe_price_id_pro:
        raise HTTPException(status_code=503, detail="Stripe not configured")

    stripe.api_key = settings.stripe_secret_key
    workspace = ctx.workspace

    if not workspace.stripe_customer_id:
        customer = stripe.Customer.create(
            email=ctx.user.email,
            metadata={"workspace_id": workspace.id},
        )
        workspace.stripe_customer_id = customer.id
        db.commit()

    session = stripe.checkout.Session.create(
        mode="subscription",
        customer=workspace.stripe_customer_id,
        line_items=[{"price": settings.stripe_price_id_pro, "quantity": 1}],
        success_url=f"{settings.frontend_url.rstrip('/')}/settings?billing=success",
        cancel_url=f"{settings.frontend_url.rstrip('/')}/settings?billing=cancel",
        metadata={"workspace_id": workspace.id},
    )
    return CheckoutOut(checkout_url=session.url)


@router.post("/portal", response_model=CheckoutOut)
def customer_portal(ctx: AuthContext = Depends(require_auth)):
    if not settings.stripe_secret_key or not ctx.workspace.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No Stripe customer on file")

    stripe.api_key = settings.stripe_secret_key
    session = stripe.billing_portal.Session.create(
        customer=ctx.workspace.stripe_customer_id,
        return_url=f"{settings.frontend_url.rstrip('/')}/settings",
    )
    return CheckoutOut(checkout_url=session.url)
