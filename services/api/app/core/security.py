from pathlib import Path

from fastapi import Header, HTTPException, status

from app.core.config import settings


def verify_auth_token(authorization: str | None = Header(default=None)) -> None:
    """Enforce bearer token when API_AUTH_TOKEN is set and not using the placeholder in dev."""
    token = settings.api_auth_token.strip()
    if not token or (settings.app_env == "development" and token == "change-me-before-remote-access"):
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    supplied = authorization.removeprefix("Bearer ").strip()
    if supplied != token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API token",
        )


def resolve_safe_asset_path(root: Path, relative_path: str) -> Path:
    """Prevent path traversal outside the configured asset root."""
    root_resolved = root.resolve()
    candidate = (root_resolved / relative_path).resolve()
    if not candidate.is_relative_to(root_resolved):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid asset path",
        )
    return candidate
