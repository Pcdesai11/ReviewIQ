import logging
import time
from typing import Any

import httpx
import jwt

from app.config import settings

logger = logging.getLogger(__name__)


def _private_key_pem() -> str:
    raw = settings.github_app_private_key
    if not raw:
        return ""
    return raw.replace("\\n", "\n")


def _rs256_available() -> bool:
    try:
        import cryptography  # noqa: F401

        return True
    except ImportError:
        return False


class GitHubAppClient:
    """GitHub App JWT auth and installation access tokens."""

    def __init__(self) -> None:
        self._base = settings.github_api_base.rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(settings.github_app_id and _private_key_pem() and _rs256_available())

    def _app_jwt(self) -> str:
        if not _rs256_available():
            raise RuntimeError(
                "cryptography package required for GitHub App JWT (install on Linux/Render, "
                "or skip GitHub App locally on Windows ARM)"
            )
        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + 600,
            "iss": settings.github_app_id,
        }
        return jwt.encode(payload, _private_key_pem(), algorithm="RS256")

    def get_installation_token(self, installation_id: int) -> str | None:
        if not self.configured:
            return None
        headers = {
            "Authorization": f"Bearer {self._app_jwt()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{self._base}/app/installations/{installation_id}/access_tokens",
                    headers=headers,
                )
                resp.raise_for_status()
                return resp.json().get("token")
        except Exception as exc:
            logger.error("Failed to get installation token: %s", exc)
            return None

    def get_oauth_token(self, code: str) -> dict[str, Any] | None:
        if not settings.github_oauth_client_id or not settings.github_oauth_client_secret:
            return None
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{self._base}/login/oauth/access_token",
                    headers={"Accept": "application/json"},
                    json={
                        "client_id": settings.github_oauth_client_id,
                        "client_secret": settings.github_oauth_client_secret,
                        "code": code,
                    },
                )
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            logger.error("OAuth token exchange failed: %s", exc)
            return None

    def get_user_profile(self, access_token: str) -> dict[str, Any] | None:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(f"{self._base}/user", headers=headers)
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            logger.error("Failed to fetch GitHub user: %s", exc)
            return None


github_app_client = GitHubAppClient()
