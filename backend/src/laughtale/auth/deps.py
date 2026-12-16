from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from laughtale.auth.security import COOKIE_NAME, decode_token
from laughtale.db.base import get_session
from laughtale.db.models import User

SessionDep = Annotated[Session, Depends(get_session)]


def current_user(
    db: SessionDep,
    token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> User:
    claims = decode_token(token, "session") if token else None
    user = db.get(User, claims["uid"]) if claims else None
    if not user or not user.is_active or claims["ver"] != user.session_version:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "로그인 필요")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
