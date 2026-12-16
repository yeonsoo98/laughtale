def _form(username, password):
    email = f"{username.lower().replace(' ', '').replace('!', '')}@example.com"
    return {"username": username, "password": password, "email": email, "agree_terms": True}


def test_requires_login(client):
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/market/providers").status_code == 401


def test_wrong_password(client):
    r = client.post("/api/auth/login", json={"username": "tester", "password": "wrongpass1"})
    assert r.status_code == 401


def test_login_logout(client):
    r = client.post("/api/auth/login", json={"username": "tester", "password": "password123"})
    assert r.status_code == 200 and r.json()["username"] == "tester"
    assert client.get("/api/auth/me").status_code == 200
    assert client.get("/api/market/providers").status_code == 200
    client.post("/api/auth/logout")
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401


def test_signup_flow(client):
    client.cookies.clear()
    assert client.get("/api/auth/config").json() == {"allow_signup": True}
    r = client.post("/api/auth/signup", json=_form("newbie", "password123"))
    assert r.status_code == 201 and r.json()["is_admin"] is False  # tester 가 먼저 있음
    assert client.get("/api/auth/me").json()["username"] == "newbie"  # 가입 즉시 로그인
    client.cookies.clear()
    r = client.post("/api/auth/signup", json=_form("NEWBIE", "password123"))
    assert r.status_code == 409  # 대소문자 무시 중복
    r = client.post("/api/auth/signup", json=_form("bad name!", "password123"))
    assert r.status_code == 422
    r = client.post("/api/auth/signup", json=_form("shorty", "short"))
    assert r.status_code == 422


def test_signup_disabled(client, monkeypatch):
    from laughtale.core.config import get_settings

    monkeypatch.setattr(get_settings(), "allow_signup", False)
    r = client.post("/api/auth/signup", json=_form("blocked", "password123"))
    assert r.status_code == 403
    assert client.get("/api/auth/config").json() == {"allow_signup": False}


def test_lockout(client):
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "lockme", "password": "badpass12"})
    r = client.post("/api/auth/login", json={"username": "lockme", "password": "badpass12"})
    assert r.status_code == 429
