"""watch groups: 묶음, 순서, 기준 PER

Revision ID: 0006
Revises: 0005
기존 memo 에 들어 있던 추천 묶음 이름을 group_name 으로 옮김.
SQLite 의 이름 없는 unique 제약을 바꾸려고 표를 새로 만들어 복사.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "watch_items_new",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("group_name", sa.String(length=40), nullable=False, server_default="관심 종목"),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_per", sa.Float(), nullable=True),
        sa.Column("memo", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "asset_id", "group_name", name="uq_watch_user_asset_group"),
    )
    op.execute(
        "INSERT INTO watch_items_new (id, user_id, asset_id, group_name, position, memo, created_at) "
        "SELECT id, user_id, asset_id, CASE WHEN memo = '' THEN '관심 종목' ELSE substr(memo, 1, 40) END, id, '', created_at FROM watch_items"
    )
    op.drop_index("ix_watch_items_user_id", table_name="watch_items")
    op.drop_table("watch_items")
    op.rename_table("watch_items_new", "watch_items")
    op.create_index("ix_watch_items_user_id", "watch_items", ["user_id"])


def downgrade() -> None:
    op.create_table(
        "watch_items_old",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("memo", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "asset_id"),
    )
    op.execute("INSERT INTO watch_items_old (id, user_id, asset_id, memo, created_at) "
               "SELECT min(id), user_id, asset_id, min(group_name), min(created_at) FROM watch_items GROUP BY user_id, asset_id")
    op.drop_index("ix_watch_items_user_id", table_name="watch_items")
    op.drop_table("watch_items")
    op.rename_table("watch_items_old", "watch_items")
    op.create_index("ix_watch_items_user_id", "watch_items", ["user_id"])
