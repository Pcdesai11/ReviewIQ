from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException

from app.config import settings

ALGORITHM = "HS256"
SESSION_DAYS = 30


def create_session_token(*, user_id: str, workspace_id: str) -> str:
    payload = {
        "sub": user_id,
        "wid": workspace_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.session_secret, algorithm=ALGORITHM)


def decode_session_token(token: str) -> tuple[str, str]:
    try:
        data = jwt.decode(token, settings.session_secret, algorithms=[ALGORITHM])
        user_id = data.get("sub")
        workspace_id = data.get("wid")
        if not user_id or not workspace_id:
            raise HTTPException(status_code=401, detail="Invalid session")
        return user_id, workspace_id
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired session") from exc
