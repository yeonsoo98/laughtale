"""DB 백업과 복원. SQLAlchemy 로 표를 JSON(gzip) 으로 떠서 SQLite, PostgreSQL 어디서나 같은 방식.

- 시세 캐시(price_bars)는 다시 받을 수 있어 기본 제외 (include_prices=True 로 포함)
- 복원은 빈 DB 에만 (실수로 덮어쓰지 않게). 스키마 버전이 다르면 먼저 마이그레이션 후 복원
"""

import gzip
import json
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import Date, DateTime, func, insert, select, text

from laughtale import __version__
from laughtale.core.config import get_settings
from laughtale.db.base import Base, engine, init_db

SKIP = {"alembic_version"}
CACHE = {"price_bars"}


def _json_default(v):
    if isinstance(v, datetime | date):
        return v.isoformat()
    raise TypeError(f"직렬화 불가: {type(v)}")


def _revision(conn) -> str | None:
    try:
        return conn.execute(text("select version_num from alembic_version")).scalar()
    except Exception:  # noqa: BLE001  테이블이 없을 때
        return None


def backup(dest_dir: Path | None = None, include_prices: bool = False) -> Path:
    from laughtale.db import models  # noqa: F401

    s = get_settings()
    dest = Path(dest_dir or s.backup_dir)
    dest.mkdir(parents=True, exist_ok=True)
    data = {}
    with engine.connect() as conn:
        rev = _revision(conn)
        for t in Base.metadata.sorted_tables:
            if t.name in SKIP or (t.name in CACHE and not include_prices):
                continue
            data[t.name] = [dict(r._mapping) for r in conn.execute(select(t))]
    doc = {"meta": {"app": "laughtale", "version": __version__, "schema": rev,
                    "created_at": datetime.now(UTC).isoformat(), "tables": {k: len(v) for k, v in data.items()}},
           "tables": data}
    path = dest / f"laughtale_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, default=_json_default)
    _prune(dest, s.backup_keep)
    return path


def _prune(dest: Path, keep: int) -> None:
    files = sorted(dest.glob("laughtale_*.json.gz"))
    for old in files[:-keep] if keep > 0 else []:
        old.unlink()


def restore(path: Path) -> dict[str, int]:
    from laughtale.db import models  # noqa: F401

    with gzip.open(path, "rt", encoding="utf-8") as f:
        doc = json.load(f)
    init_db()
    counts = {}
    with engine.begin() as conn:
        rev = _revision(conn)
        if doc["meta"].get("schema") and doc["meta"]["schema"] != rev:
            raise RuntimeError(f"스키마 버전 다름 (백업 {doc['meta']['schema']}, DB {rev}). 같은 버전 코드로 복원")
        users = Base.metadata.tables["users"]
        if conn.execute(select(func.count()).select_from(users)).scalar():
            raise RuntimeError("DB 가 비어 있지 않음. 새 DB 에만 복원 가능")
        for t in Base.metadata.sorted_tables:
            rows = doc["tables"].get(t.name)
            if not rows:
                continue
            conv = {c.name: c.type for c in t.columns if isinstance(c.type, Date | DateTime)}
            for r in rows:
                for k, typ in conv.items():
                    if r.get(k):
                        r[k] = (datetime.fromisoformat(r[k]) if isinstance(typ, DateTime)
                                else date.fromisoformat(r[k]))
            conn.execute(insert(t), rows)
            counts[t.name] = len(rows)
            if conn.dialect.name == "postgresql" and "id" in t.c:  # 자동 번호를 복원한 최대값 뒤로
                conn.execute(text(f"select setval(pg_get_serial_sequence('{t.name}', 'id'), "
                                  f"coalesce((select max(id) from {t.name}), 1))"))
    return counts
