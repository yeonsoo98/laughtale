import os
import tempfile

# 앱 import 전에 테스트용 DB, 키 지정
_tmp = tempfile.mkdtemp()
os.environ["LT_DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["LT_SECRET_KEY"] = "test-secret-key-0123456789-abcdefghij"

import pytest
from fastapi.testclient import TestClient

from laughtale.api.main import app
from laughtale.auth.security import hash_password
from laughtale.db.base import SessionLocal, init_db
from laughtale.db.models import User


@pytest.fixture(scope="session")
def client():
    init_db()
    with SessionLocal() as db:
        db.add(User(username="tester", password_hash=hash_password("password123")))
        db.commit()
    with TestClient(app) as c:
        yield c
