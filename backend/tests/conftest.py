import os
import tempfile

# 앱 import 전에 테스트용 DB, 키 지정
_tmp = tempfile.mkdtemp()
os.environ["LT_DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["LT_SECRET_KEY"] = "test-secret-key-0123456789-abcdefghij"
# .env 에 실제 키가 있어도 테스트는 외부 호출 없이 (키가 필요한 provider 는 꺼짐)
for _k in ("LT_ECOS_API_KEY", "LT_DATA_GO_KR_KEY", "LT_ANTHROPIC_API_KEY", "LT_DART_API_KEY"):
    os.environ[_k] = ""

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
