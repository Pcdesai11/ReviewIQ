import logging
import re
import uuid

from sqlalchemy.orm import Session

from app.db.tenant import GitHubInstallation, User, Workspace, WorkspaceMember

logger = logging.getLogger(__name__)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "workspace"


def get_or_create_user_from_github(db: Session, profile: dict) -> User:
    github_id = int(profile["id"])
    user = db.query(User).filter(User.github_id == github_id).first()
    if user:
        user.login = profile.get("login", user.login)
        user.name = profile.get("name") or user.name or user.login
        user.avatar_url = profile.get("avatar_url") or user.avatar_url
        user.email = profile.get("email") or user.email
        db.commit()
        db.refresh(user)
        return user

    user = User(
        id=str(uuid.uuid4()),
        github_id=github_id,
        login=profile["login"],
        name=profile.get("name") or profile["login"],
        avatar_url=profile.get("avatar_url") or "",
        email=profile.get("email"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_or_create_personal_workspace(db: Session, user: User) -> Workspace:
    slug = _slugify(user.login)
    workspace = db.query(Workspace).filter(Workspace.slug == slug).first()
    if workspace:
        _ensure_membership(db, workspace.id, user.id)
        return workspace

    workspace = Workspace(
        id=str(uuid.uuid4()),
        name=f"{user.login}'s workspace",
        slug=slug,
    )
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    _ensure_membership(db, workspace.id, user.id, role="admin")
    return workspace


def _ensure_membership(db: Session, workspace_id: str, user_id: str, role: str = "admin") -> None:
    existing = (
        db.query(WorkspaceMember)
        .filter(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
        .first()
    )
    if existing:
        return
    db.add(
        WorkspaceMember(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            user_id=user_id,
            role=role,
        )
    )
    db.commit()


def resolve_workspace_for_installation(
    db: Session,
    *,
    installation_id: int,
    account_login: str,
    account_type: str,
    sender_github_id: int | None,
) -> Workspace:
    existing = (
        db.query(GitHubInstallation)
        .filter(GitHubInstallation.installation_id == installation_id)
        .first()
    )
    if existing:
        existing.active = True
        existing.account_login = account_login
        existing.account_type = account_type
        db.commit()
        return db.get(Workspace, existing.workspace_id)

    workspace: Workspace | None = None
    if sender_github_id:
        user = db.query(User).filter(User.github_id == sender_github_id).first()
        if user:
            workspace = get_or_create_personal_workspace(db, user)

    if not workspace:
        slug = _slugify(account_login)
        workspace = db.query(Workspace).filter(Workspace.slug == slug).first()
        if not workspace:
            workspace = Workspace(
                id=str(uuid.uuid4()),
                name=account_login,
                slug=slug,
            )
            db.add(workspace)
            db.commit()
            db.refresh(workspace)

    db.add(
        GitHubInstallation(
            id=str(uuid.uuid4()),
            workspace_id=workspace.id,
            installation_id=installation_id,
            account_login=account_login,
            account_type=account_type,
            active=True,
        )
    )
    db.commit()
    return workspace


def workspace_for_webhook_payload(db: Session, payload: dict) -> str | None:
    installation = payload.get("installation") or {}
    installation_id = installation.get("id")
    if not installation_id:
        return None
    row = (
        db.query(GitHubInstallation)
        .filter(
            GitHubInstallation.installation_id == installation_id,
            GitHubInstallation.active.is_(True),
        )
        .first()
    )
    return row.workspace_id if row else None


def user_has_active_installation(db: Session, workspace_id: str) -> bool:
    return (
        db.query(GitHubInstallation)
        .filter(
            GitHubInstallation.workspace_id == workspace_id,
            GitHubInstallation.active.is_(True),
        )
        .count()
        > 0
    )
