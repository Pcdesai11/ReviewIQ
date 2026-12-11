from dataclasses import dataclass

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.session import decode_session_token
from app.config import settings
from app.db.session import get_db
from app.db.tenant import User, Workspace, WorkspaceMember


@dataclass
class AuthContext:
    user: User
    workspace: Workspace


def get_optional_auth(
    reviewiq_session: str | None = Cookie(default=None, alias=settings.session_cookie_name),
    db: Session = Depends(get_db),
) -> AuthContext | None:
    if not reviewiq_session:
        return None
    user_id, workspace_id = decode_session_token(reviewiq_session)
    user = db.get(User, user_id)
    workspace = db.get(Workspace, workspace_id)
    if not user or not workspace:
        return None
    member = (
        db.query(WorkspaceMember)
        .filter(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
        .first()
    )
    if not member:
        return None
    return AuthContext(user=user, workspace=workspace)


def require_auth(ctx: AuthContext | None = Depends(get_optional_auth)) -> AuthContext:
    if settings.saas_mode and not ctx:
        raise HTTPException(status_code=401, detail="Authentication required")
    if not ctx:
        raise HTTPException(status_code=401, detail="Authentication required")
    return ctx
