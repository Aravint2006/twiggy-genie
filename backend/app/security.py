import hashlib
import hmac
import secrets
import time

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import TOKEN_TTL_DAYS
from .db import get_db
from .models import Token, User


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split("$")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db: Session, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(Token(token_hash=_digest(token), user_id=user_id,
                 expires_at=time.time() + TOKEN_TTL_DAYS * 86400))
    db.commit()
    return token  # only the hash is stored


def user_from_token(db: Session, token: str) -> User | None:
    """Shared by REST now and by the MCP server in Milestone 3."""
    row = db.get(Token, _digest(token))
    if row is None or row.expires_at < time.time():
        return None
    return db.get(User, row.user_id)


bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    user = user_from_token(db, creds.credentials) if creds else None
    if user is None:
        raise HTTPException(401, "Invalid or missing token", headers={"WWW-Authenticate": "Bearer"})
    return user
