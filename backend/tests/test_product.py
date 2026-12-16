"""제품화: 이메일 확인, 비밀번호 재설정, 변경, 탈퇴, 이용권."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from laughtale.api.main import app
from laughtale.api.routers import auth
from laughtale.billing.plans import is_pro
from laughtale.core import mail
from laughtale.core.config import Settings, check_production, get_settings
from laughtale.db.base import SessionLocal
from laughtale.db.models import Account, User

PW = "password123"


@pytest.fixture
def box(client, monkeypatch):
    """보낸 메일 모음 + 횟수 제한 초기화."""
    stores = (auth._FAILS, auth._SIGNUPS, auth._MAILS)
    for store in stores:
        store.clear()
    sent = []
    monkeypatch.setattr(mail, "send", lambda to, subject, body: sent.append((to, subject, body)) or True)
    yield sent
    for store in stores:
        store.clear()


def join(name, email=None, agree=True):
    c = TestClient(app)
    r = c.post("/api/auth/signup", json={"username": name, "password": PW,
                                         "email": email or f"{name}@example.com", "agree_terms": agree})
    return c, r


def token(sent, path):
    return re.search(rf"/{path}#(\S+)", sent[-1][2]).group(1)


def test_signup_needs_terms_and_email(box):
    assert join("noagree", agree=False)[1].status_code == 400
    assert join("bademail", email="not-an-email")[1].status_code == 422


def test_verify_email(box):
    c, r = join("ver1", email="Ver1@Example.com")
    assert r.status_code == 201
    assert r.json()["email"] == "ver1@example.com" and r.json()["email_verified"] is False
    t = token(box, "verify")
    # 확인 링크로 비밀번호를 바꾸거나 로그인할 수 없음
    assert c.post("/api/auth/password/reset", json={"token": t, "password": "another-pass1"}).status_code == 400
    assert TestClient(app, cookies={"lt_session": t}).get("/api/auth/me").status_code == 401
    assert TestClient(app).post("/api/auth/verify", json={"token": t}).status_code == 204
    assert c.get("/api/auth/me").json()["email_verified"] is True
    assert join("ver2", email="ver1@example.com")[1].status_code == 409


def test_unverified_email_can_be_reclaimed(box):
    join("squat", email="owner@example.com")
    old = token(box, "verify")
    _, r = join("owner", email="owner@example.com")
    assert r.status_code == 201
    assert TestClient(app).post("/api/auth/verify", json={"token": old}).status_code == 400


def test_reset_password_once_and_logs_out(box):
    c, _ = join("reset1")
    anon = TestClient(app)
    for email in ("reset1@example.com", "nobody@example.com"):
        assert anon.post("/api/auth/password/forgot", json={"email": email}).status_code == 204
    assert len(box) == 1  # 가입 메일뿐. 확인 전 주소, 없는 주소에는 보내지 않음
    anon.post("/api/auth/verify", json={"token": token(box, "verify")})
    anon.post("/api/auth/password/forgot", json={"email": "reset1@example.com"})
    t = token(box, "reset")
    assert anon.post("/api/auth/password/reset", json={"token": t, "password": "new-password1"}).status_code == 204
    assert anon.post("/api/auth/password/reset", json={"token": t, "password": "new-password2"}).status_code == 400
    assert c.get("/api/auth/me").status_code == 401
    assert anon.post("/api/auth/login", json={"username": "reset1", "password": PW}).status_code == 401
    assert anon.post("/api/auth/login", json={"username": "reset1", "password": "new-password1"}).status_code == 200


def test_change_password_keeps_this_device(box):
    c, _ = join("chg1")
    other = TestClient(app)
    other.post("/api/auth/login", json={"username": "chg1", "password": PW})
    assert c.post("/api/auth/password", json={"current": "wrong-pass", "password": "new-password1"}).status_code == 400
    assert c.post("/api/auth/password", json={"current": PW, "password": "new-password1"}).status_code == 200
    assert c.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401


def test_mail_limit(box):
    c, _ = join("many")
    codes = [c.post("/api/auth/verify/resend").status_code for _ in range(4)]
    assert codes == [204, 204, 429, 429]  # 가입 메일 1통 포함 3통까지


def test_delete_account_removes_data(box):
    c, r = join("bye")
    uid = r.json()["id"]
    r = c.post("/api/accounts", json={"name": "a", "broker": "manual", "account_type": "general"})
    assert r.status_code == 201, r.text
    assert c.post("/api/auth/delete", json={"password": "wrong-pass"}).status_code == 400
    assert c.post("/api/auth/delete", json={"password": PW}).status_code == 204
    with SessionLocal() as db:
        assert db.get(User, uid) is None
        assert not db.scalars(select(Account).where(Account.user_id == uid)).all()


def test_plans(box, monkeypatch):
    c, r = join("plan1")
    info = TestClient(app).get("/api/plans").json()
    assert (info["monthly"], info["yearly"], info["enforced"]) == (5900, 59000, False)
    assert c.get("/api/tax/rules").status_code == 200  # 지금은 모두 열림
    monkeypatch.setattr(get_settings(), "enforce_plans", True)
    paid = ["/api/tax/rules", "/api/valuation/easy?provider=krx&symbol=005930", "/api/forecast/models", "/api/watch/items/1/analysis"]
    assert [c.get(p).status_code for p in paid] == [402] * 4
    pension = {"pension_savings": 1, "irp": 1, "gross_salary": 1}
    assert c.post("/api/tax/pension-credit", json=pension).status_code == 402
    assert c.get("/api/accounts").status_code == 200
    assert TestClient(app).get("/api/tax/rules").status_code == 401
    with SessionLocal() as db:
        db.get(User, r.json()["id"]).plan = "pro"
        db.commit()
    assert c.get("/api/tax/rules").status_code == 200


def test_plan_expiry():
    now = datetime.now(UTC)
    assert not is_pro(User(is_admin=False, plan="free"))
    assert is_pro(User(is_admin=False, plan="pro", plan_until=now + timedelta(days=1)))
    expired = (now - timedelta(days=1)).replace(tzinfo=None)
    assert not is_pro(User(is_admin=False, plan="pro", plan_until=expired))
    assert is_pro(User(is_admin=True, plan="free"))


def test_production_needs_real_key():
    with pytest.raises(RuntimeError):
        check_production(Settings(_env_file=None, env="prod", secret_key="change-me-to-a-long-random-string-0123"))
