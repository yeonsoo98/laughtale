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


def test_signup_disabled(client):
    r = client.post("/api/auth/signup", json={"username": "newbie", "password": "password123"})
    assert r.status_code == 403


def test_lockout(client):
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "lockme", "password": "badpass12"})
    r = client.post("/api/auth/login", json={"username": "lockme", "password": "badpass12"})
    assert r.status_code == 429
