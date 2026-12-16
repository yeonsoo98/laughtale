import re
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, status
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.auth.security import (
    COOKIE_NAME,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from laughtale.billing.plans import catalog, is_pro
from laughtale.core import mail
from laughtale.core.config import get_settings
from laughtale.db.models import Asset, User

router = APIRouter(prefix="/auth", tags=["auth"])
plans_router = APIRouter(tags=["plans"])

# 무차별 대입 방지: 같은 IP+아이디 5회 실패 시 5분 잠금 (단일 프로세스 기준)
_FAILS: dict[str, list[float]] = defaultdict(list)
MAX_FAILS, WINDOW = 5, 300
# 가입 남용 방지: 같은 IP 1시간에 5개까지
_SIGNUPS: dict[str, list[float]] = defaultdict(list)
MAX_SIGNUPS, SIGNUP_WINDOW = 5, 3600
# 메일 남용 방지: 받는 주소마다, IP 마다 1시간 한도
_MAILS: dict[str, list[float]] = defaultdict(list)
MAX_MAILS_PER_ADDRESS, MAX_MAILS_PER_IP, MAIL_WINDOW = 3, 10, 3600

VERIFY_TTL = timedelta(hours=24)
RESET_TTL = timedelta(minutes=30)


def _email(v: str) -> str:
    v = v.strip().lower()
    if len(v) > 254 or not re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9\-]+(\.[a-z0-9\-]+)+", v):
        raise ValueError("이메일 형식 확인")
    return v


Email = Annotated[str, AfterValidator(_email)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: Password


class SignupIn(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: Password
    email: Email
    agree_terms: bool


class EmailIn(BaseModel):
    email: Email


class EmailChangeIn(EmailIn):
    password: str = Field(max_length=128)


class TokenIn(BaseModel):
    token: str = Field(max_length=1000)


class ResetIn(TokenIn):
    password: Password


class PasswordChangeIn(BaseModel):
    current: str = Field(max_length=128)
    password: Password


class DeleteIn(BaseModel):
    password: str = Field(max_length=128)


class Me(BaseModel):
    id: int
    username: str
    is_admin: bool
    email: str | None
    email_verified: bool
    pro: bool
    plan_until: datetime | None


def _me(u: User) -> Me:
    return Me(id=u.id, username=u.username, is_admin=u.is_admin, email=u.email,
              email_verified=u.email_verified_at is not None, pro=is_pro(u), plan_until=u.plan_until)


def _ip(request: Request) -> str:
    return request.client.host if request.client else "-"


def _recent(store: dict[str, list[float]], key: str, window: int) -> list[float]:
    now = time.time()
    store[key] = [t for t in store[key] if now - t < window]
    return store[key]


def _set_cookie(resp: Response, user: User) -> None:
    s = get_settings()
    token = create_token("session", user, timedelta(minutes=s.access_token_minutes))
    resp.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax",
                    secure=s.cookie_secure, max_age=s.access_token_minutes * 60)


def _check_password(user: User, password: str) -> None:
    """로그인한 상태의 비밀번호 확인 (변경, 탈퇴). 로그인과 같은 횟수 제한."""
    fails = _recent(_FAILS, f"confirm:{user.id}", WINDOW)
    if len(fails) >= MAX_FAILS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "확인 시도 초과, 5분 후 재시도")
    if not verify_password(password, user.password_hash):
        fails.append(time.time())
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "현재 비밀번호 불일치")


def _release_unverified(db, email: str, me: int | None = None) -> None:
    """확인된 주소면 거절, 남이 확인 없이 적어 둔 주소면 그쪽에서 뺌 (남의 주소 선점 방지)."""
    holder = db.scalar(select(User).where(User.email == email))
    if not holder or holder.id == me:
        return
    if holder.email_verified_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 쓰는 이메일")
    holder.email = None
    db.flush()


def _commit_unique(db) -> None:
    try:
        db.commit()
    except IntegrityError as e:  # 같은 순간에 들어온 중복
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 쓰는 아이디 또는 이메일") from e


def _mail_allowed(ip: str, email: str) -> bool:
    by_ip = _recent(_MAILS, f"ip:{ip}", MAIL_WINDOW)
    by_to = _recent(_MAILS, f"to:{email}", MAIL_WINDOW)
    if len(by_ip) >= MAX_MAILS_PER_IP or len(by_to) >= MAX_MAILS_PER_ADDRESS:
        return False
    by_ip.append(time.time())
    by_to.append(time.time())
    return True


def _link(path: str, token: str) -> str:
    # 토큰은 # 뒤에 둬서 서버 접속 기록에 남거나 다른 사이트로 넘어가지 않게
    return f"{get_settings().public_url.rstrip('/')}/{path}#{token}"


def _send_verify(tasks: BackgroundTasks, user: User) -> None:
    link = _link("verify", create_token("verify", user, VERIFY_TTL))
    tasks.add_task(mail.send, user.email, "[laughtale] 이메일 확인",
                   f"아래 주소를 열면 이메일 확인 완료 (24시간 유효)\n\n{link}\n\n직접 가입하지 않았다면 이 메일은 무시")


@router.post("/login", response_model=Me)
def login(body: Credentials, request: Request, response: Response, db: SessionDep):
    key = f"{_ip(request)}:{body.username}"
    if len(_recent(_FAILS, key, WINDOW)) >= MAX_FAILS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "로그인 시도 초과, 5분 후 재시도")
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        _FAILS[key].append(time.time())
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "아이디 또는 비밀번호 불일치")
    _FAILS.pop(key, None)
    _set_cookie(response, user)
    return _me(user)


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)


@router.get("/config")
def auth_config():
    """로그인 화면이 가입 링크를 보여줄지 판단용 (로그인 불필요)."""
    return {"allow_signup": get_settings().allow_signup}


@router.get("/me", response_model=Me)
def me(user: CurrentUser):
    return _me(user)


@router.post("/signup", response_model=Me, status_code=201)
def signup(body: SignupIn, request: Request, response: Response, db: SessionDep, tasks: BackgroundTasks):
    if not get_settings().allow_signup:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "공개 가입 비활성")
    if not body.agree_terms:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "이용약관, 개인정보 처리방침 동의 필요")
    ip = _ip(request)
    if len(_recent(_SIGNUPS, ip, SIGNUP_WINDOW)) >= MAX_SIGNUPS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "가입 요청 초과, 잠시 후 재시도")
    if db.scalar(select(User).where(func.lower(User.username) == body.username.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 있는 아이디")
    _release_unverified(db, body.email)
    # 첫 가입자는 관리자
    first = (db.scalar(select(func.count()).select_from(User)) or 0) == 0
    user = User(username=body.username, password_hash=hash_password(body.password), is_admin=first,
                email=body.email, terms_agreed_at=datetime.now(UTC))
    db.add(user)
    _commit_unique(db)
    _SIGNUPS[ip].append(time.time())
    if _mail_allowed(ip, body.email):
        _send_verify(tasks, user)
    _set_cookie(response, user)
    return _me(user)


@router.post("/email", response_model=Me)
def change_email(body: EmailChangeIn, request: Request, user: CurrentUser, db: SessionDep, tasks: BackgroundTasks):
    """이메일 등록, 변경. 새 주소는 다시 확인해야 함."""
    _check_password(user, body.password)
    if body.email == user.email and user.email_verified_at:
        return _me(user)
    _release_unverified(db, body.email, user.id)
    if not _mail_allowed(_ip(request), body.email):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "메일 요청 초과, 1시간 후 재시도")
    user.email, user.email_verified_at = body.email, None
    _commit_unique(db)
    _send_verify(tasks, user)
    return _me(user)


@router.post("/verify/resend", status_code=204)
def resend_verify(request: Request, user: CurrentUser, tasks: BackgroundTasks):
    if not user.email or user.email_verified_at:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "확인할 이메일 없음")
    if not _mail_allowed(_ip(request), user.email):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "메일 요청 초과, 1시간 후 재시도")
    _send_verify(tasks, user)


@router.post("/verify", status_code=204)
def verify_email(body: TokenIn, db: SessionDep):
    claims = decode_token(body.token, "verify")
    user = db.get(User, claims["uid"]) if claims else None
    if not user or not user.email or claims["email"] != user.email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "링크 만료 또는 잘못된 링크")
    if not user.email_verified_at:
        user.email_verified_at = datetime.now(UTC)
        db.commit()


@router.post("/password/forgot", status_code=204)
def forgot_password(body: EmailIn, request: Request, db: SessionDep, tasks: BackgroundTasks):
    """가입 여부를 알려 주지 않도록 항상 같은 응답. 확인된 이메일에만 발송."""
    if not _mail_allowed(_ip(request), body.email):
        return
    user = db.scalar(select(User).where(User.email == body.email))
    if not user or not user.is_active or not user.email_verified_at:
        return
    link = _link("reset", create_token("reset", user, RESET_TTL))
    tasks.add_task(mail.send, user.email, "[laughtale] 비밀번호 재설정",
                   f"아이디: {user.username}\n아래 주소에서 새 비밀번호 설정 (30분 유효, 한 번만 사용)\n\n{link}\n\n"
                   "요청한 적이 없다면 이 메일은 무시")


@router.post("/password/reset", status_code=204)
def reset_password(body: ResetIn, db: SessionDep):
    claims = decode_token(body.token, "reset")
    user = db.get(User, claims["uid"]) if claims else None
    # 비밀번호나 이메일이 바뀐 뒤에는 예전 링크를 쓸 수 없음
    if (not user or not user.is_active or claims["ver"] != user.session_version
            or claims["email"] != user.email):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "링크 만료 또는 이미 사용한 링크")
    user.password_hash = hash_password(body.password)
    user.session_version += 1
    db.commit()


@router.post("/password", response_model=Me)
def change_password(body: PasswordChangeIn, user: CurrentUser, db: SessionDep, response: Response):
    """변경하면 다른 기기는 모두 로그아웃, 지금 기기는 유지."""
    _check_password(user, body.current)
    user.password_hash = hash_password(body.password)
    user.session_version += 1
    db.commit()
    _set_cookie(response, user)
    return _me(user)


@router.post("/delete", status_code=204)
def delete_me(body: DeleteIn, user: CurrentUser, db: SessionDep, response: Response):
    """탈퇴. 계좌, 거래, 기록, 관심 종목까지 바로 삭제 (외래키 CASCADE)."""
    _check_password(user, body.password)
    if user.is_admin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "관리자 계정은 화면에서 탈퇴 불가")
    uid = user.id
    db.delete(user)
    db.flush()
    db.execute(delete(Asset).where(Asset.owner_id == uid))  # 직접 등록한 자산 이름도 남기지 않음
    db.commit()
    response.delete_cookie(COOKIE_NAME)


@plans_router.get("/plans")
def plans():
    """요금 안내 화면용 (로그인 불필요)."""
    return catalog()
