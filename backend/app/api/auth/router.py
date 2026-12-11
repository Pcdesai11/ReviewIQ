import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.deps import AuthContext, get_optional_auth, require_auth
from app.auth.session import create_session_token
from app.config import settings
from app.db.session import get_db
from app.integrations.github_app import github_app_client
from app.services.tenant import (
    get_or_create_personal_workspace,
    get_or_create_user_from_github,
    user_has_active_installation,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class MeOut(BaseModel):
    user_id: str
    login: str
    name: str
    avatar_url: str
    workspace_id: str
    workspace_name: str
    workspace_plan: str
    has_github_installation: bool


class SessionOut(BaseModel):
    authenticated: bool
    user: MeOut | None = None


@router.get("/github/login")
def github_login():
    if not settings.github_oauth_client_id:
        raise HTTPException(status_code=503, detail="GitHub OAuth not configured")
    params = {
        "client_id": settings.github_oauth_client_id,
        "redirect_uri": f"{settings.backend_url.rstrip('/')}/auth/github/callback",
        "scope": "read:user user:email",
        "state": secrets.token_urlsafe(16),
    }
    return RedirectResponse(f"https://github.com/login/oauth/authorize?{urlencode(params)}")


@router.get("/github/callback")
def github_callback(code: str = Query(...), db: Session = Depends(get_db)):
    token_data = github_app_client.get_oauth_token(code)
    if not token_data or "access_token" not in token_data:
        raise HTTPException(status_code=400, detail="OAuth token exchange failed")

    profile = github_app_client.get_user_profile(token_data["access_token"])
    if not profile:
        raise HTTPException(status_code=400, detail="Could not load GitHub profile")

    user = get_or_create_user_from_github(db, profile)
    workspace = get_or_create_personal_workspace(db, user)
    session_token = create_session_token(user_id=user.id, workspace_id=workspace.id)

    dest = "/onboarding" if not user_has_active_installation(db, workspace.id) else "/dashboard"
    response = RedirectResponse(f"{settings.frontend_url.rstrip('/')}{dest}")
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_token,
        httponly=True,
        secure=not settings.debug,
        samesite="none" if not settings.debug else "lax",
        max_age=30 * 24 * 3600,
        path="/",
    )
    return response


@router.get("/github/install")
def github_install(_: AuthContext = Depends(require_auth)):
    return RedirectResponse(settings.github_install_url)


@router.post("/logout")
def logout():
    response = RedirectResponse(f"{settings.frontend_url.rstrip('/')}/")
    response.delete_cookie(settings.session_cookie_name, path="/")
    return response


@router.get("/me", response_model=SessionOut)
def get_me(
    ctx: AuthContext | None = Depends(get_optional_auth),
    db: Session = Depends(get_db),
):
    if not ctx:
        return SessionOut(authenticated=False, user=None)
    return SessionOut(
        authenticated=True,
        user=MeOut(
            user_id=ctx.user.id,
            login=ctx.user.login,
            name=ctx.user.name,
            avatar_url=ctx.user.avatar_url,
            workspace_id=ctx.workspace.id,
            workspace_name=ctx.workspace.name,
            workspace_plan=ctx.workspace.plan,
            has_github_installation=user_has_active_installation(db, ctx.workspace.id),
        ),
    )
