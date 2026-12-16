"""manual assets belong to one user

직접 등록한 자산(예금, 장외채권 등)을 사용자별로 분리. 이미 여러 사용자가 같이 쓰던 행은 사용자 수만큼 복사.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s"}
# 자산을 가리키는 표와, 그 행의 사용자를 찾는 방법
DIRECT = ("watch_items", "valuation_notes", "journal_entries")


def _drop_old_unique(b) -> None:
    for u in sa.inspect(op.get_bind()).get_unique_constraints("assets"):
        if set(u["column_names"]) == {"provider", "symbol"}:
            # SQLite 는 이름 없는 제약이라 naming_convention 으로 붙은 이름을 씀
            b.drop_constraint(u["name"] or "uq_assets_provider", type_="unique")


def upgrade() -> None:
    with op.batch_alter_table("assets", naming_convention=NAMING) as b:
        b.add_column(sa.Column("owner_id", sa.Integer(), nullable=False, server_default="0"))
        _drop_old_unique(b)
        b.create_unique_constraint("uq_assets_provider_symbol_owner", ["provider", "symbol", "owner_id"])
    _split_manual()


def _split_manual() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text("select id, symbol, name, asset_class, market, currency, provider from assets "
                                "where provider = 'manual' and owner_id = 0")).mappings().all()
    for a in rows:
        users = {r[0] for r in conn.execute(sa.text(
            "select distinct c.user_id from transactions t join accounts c on c.id = t.account_id where t.asset_id = :a"),
            {"a": a["id"]})}
        for t in DIRECT:
            users |= {r[0] for r in conn.execute(sa.text(f"select distinct user_id from {t} where asset_id = :a"), {"a": a["id"]})}
        for i, uid in enumerate(sorted(users)):
            if i == 0:
                conn.execute(sa.text("update assets set owner_id = :u where id = :a"), {"u": uid, "a": a["id"]})
                continue
            conn.execute(sa.text("insert into assets (symbol, name, asset_class, market, currency, provider, owner_id) "
                                 "values (:symbol, :name, :asset_class, :market, :currency, :provider, :u)"),
                         {**{k: a[k] for k in a if k != "id"}, "u": uid})
            new = conn.execute(sa.text("select id from assets where provider = 'manual' and symbol = :s and owner_id = :u"),
                               {"s": a["symbol"], "u": uid}).scalar_one()
            conn.execute(sa.text("update transactions set asset_id = :n where asset_id = :a and account_id in "
                                 "(select id from accounts where user_id = :u)"), {"n": new, "a": a["id"], "u": uid})
            for t in DIRECT:
                conn.execute(sa.text(f"update {t} set asset_id = :n where asset_id = :a and user_id = :u"),
                             {"n": new, "a": a["id"], "u": uid})


def downgrade() -> None:
    raise NotImplementedError("사용자별로 나눈 자산을 다시 합칠 수 없음. 백업에서 복원")
