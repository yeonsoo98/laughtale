"""비밀번호 해시(argon2)와 JWT 세션 토큰."""

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from laughtale.core.config import get_settings
from laughtale.db.models import User

_ph = PasswordHasher()
ALGORITHM = "HS256"
COOKIE_NAME = "lt_session"


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_token(kind: str, user: User, ttl: timedelta) -> str:
    """kind: session(로그인), verify(이메일 확인), reset(비밀번호 재설정). 서로 바꿔 쓸 수 없음."""
    now = datetime.now(UTC)
    payload = {"sub": str(user.id), "typ": kind, "ver": user.session_version, "iat": now, "exp": now + ttl}
    if kind != "session":
        payload["email"] = user.email
    return jwt.encode(payload, get_settings().secret_key, algorithm=ALGORITHM)


def decode_token(token: str, kind: str) -> dict | None:
    try:
        p = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
        if p.get("typ", "session") != kind:  # typ 없는 토큰은 예전 로그인
            return None
        return {"uid": int(p["sub"]), "ver": int(p.get("ver", 0)), "email": p.get("email")}
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
