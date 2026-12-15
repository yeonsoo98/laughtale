import time
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.auth.security import (
    COOKIE_NAME,
    create_access_token,
    hash_password,
    verify_password,
)
from laughtale.core.config import get_settings
from laughtale.db.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

# 무차별 대입 방지: 같은 IP+아이디 5회 실패 시 5분 잠금 (단일 프로세스 기준)
_FAILS: dict[str, list[float]] = defaultdict(list)
MAX_FAILS, WINDOW = 5, 300
# 가입 남용 방지: 같은 IP 1시간에 5개까지
_SIGNUPS: dict[str, list[float]] = defaultdict(list)
MAX_SIGNUPS, SIGNUP_WINDOW = 5, 3600


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)


class SignupIn(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)


class Me(BaseModel):
    id: int
    username: str
    is_admin: bool


def _set_cookie(resp: Response, user_id: int) -> None:
    s = get_settings()
    resp.set_cookie(
        COOKIE_NAME, create_access_token(user_id), httponly=True, samesite="lax",
        secure=s.cookie_secure, max_age=s.access_token_minutes * 60,
    )


@router.post("/login", response_model=Me)
def login(body: Credentials, request: Request, response: Response, db: SessionDep):
    key = f"{request.client.host if request.client else '-'}:{body.username}"
    now = time.time()
    _FAILS[key] = [t for t in _FAILS[key] if now - t < WINDOW]
    if len(_FAILS[key]) >= MAX_FAILS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "로그인 시도 초과, 5분 후 재시도")
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        _FAILS[key].append(now)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "아이디 또는 비밀번호 불일치")
    _FAILS.pop(key, None)
    _set_cookie(response, user.id)
    return Me(id=user.id, username=user.username, is_admin=user.is_admin)


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)


@router.get("/config")
def auth_config():
    """로그인 화면이 가입 링크를 보여줄지 판단용 (로그인 불필요)."""
    return {"allow_signup": get_settings().allow_signup}


@router.get("/me", response_model=Me)
def me(user: CurrentUser):
    return Me(id=user.id, username=user.username, is_admin=user.is_admin)


@router.post("/signup", response_model=Me, status_code=201)
def signup(body: SignupIn, request: Request, response: Response, db: SessionDep):
    if not get_settings().allow_signup:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "공개 가입 비활성")
    ip = request.client.host if request.client else "-"
    now = time.time()
    _SIGNUPS[ip] = [t for t in _SIGNUPS[ip] if now - t < SIGNUP_WINDOW]
    if len(_SIGNUPS[ip]) >= MAX_SIGNUPS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "가입 요청 초과, 잠시 후 재시도")
    if db.scalar(select(User).where(func.lower(User.username) == body.username.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 있는 아이디")
    # 첫 가입자는 관리자
    first = (db.scalar(select(func.count()).select_from(User)) or 0) == 0
    user = User(username=body.username, password_hash=hash_password(body.password), is_admin=first)
    db.add(user)
    db.commit()
    _SIGNUPS[ip].append(now)
    _set_cookie(response, user.id)
    return Me(id=user.id, username=user.username, is_admin=user.is_admin)
