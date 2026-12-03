"""Authentication, password hashing, URL validation, and path safety helpers."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.config import web_settings
from backend.app.db.models import User
from backend.app.db.session import get_db

_GITHUB_URL_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")
_COMMIT_HASH_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 120_000).hex()
    return f"{salt}${dk}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 120_000).hex()
    return hmac.compare_digest(dk, expected)


def create_access_token(user_id: int, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=web_settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, web_settings.jwt_secret, algorithm=web_settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, web_settings.jwt_secret, algorithms=[web_settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc


def get_or_create_default_user(db: Session) -> User:
    user = db.query(User).filter(User.email == "workspace@n01.local").first()
    if not user:
        user = User(
            email="workspace@n01.local",
            full_name="N01 Workspace",
            password_hash=hash_password("n01-public-workspace"),
        )
        db.add(user)
        db.flush()
        db.commit()
        db.refresh(user)
    return user


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        return get_or_create_default_user(db)
    payload = decode_access_token(creds.credentials)
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def validate_github_url(url: str) -> tuple[str, str]:
    """Validate GitHub HTTPS URL and return (normalized_url, repo_name)."""
    cleaned = url.strip()
    m = _GITHUB_URL_RE.match(cleaned)
    if not m:
        raise HTTPException(
            status_code=400,
            detail="Only public HTTPS GitHub repository URLs (https://github.com/<owner>/<repo>) are permitted.",
        )
    owner, repo = m.group(1), m.group(2)
    return f"https://github.com/{owner}/{repo}.git", repo


def validate_commit_ref(commit: str | None) -> str | None:
    if not commit:
        return None
    cleaned = commit.strip()
    if not _COMMIT_HASH_RE.match(cleaned) and not re.match(r"^v?\d+\.\d+\.\d+$", cleaned):
        raise HTTPException(status_code=400, detail="Invalid commit hash or release tag format.")
    return cleaned


def safe_join(base: Path, *parts: str) -> Path:
    target = (base / Path(*parts)).resolve()
    base_resolved = base.resolve()
    if target != base_resolved and base_resolved not in target.parents:
        raise HTTPException(status_code=400, detail="Invalid path.")
    return target
