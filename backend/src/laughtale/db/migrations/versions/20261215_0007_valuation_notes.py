"""valuation notes and watch scenarios

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("watch_items") as b:
        b.add_column(sa.Column("scenarios", sa.JSON(), nullable=True))
    op.create_table(
        "valuation_notes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("method", sa.String(length=20), nullable=False),
        sa.Column("multiple", sa.Float(), nullable=False),
        sa.Column("metric", sa.Float(), nullable=True),
        sa.Column("metric_label", sa.String(length=40), nullable=False),
        sa.Column("price_at", sa.Float(), nullable=False),
        sa.Column("fair", sa.Float(), nullable=False),
        sa.Column("scenarios", sa.JSON(), nullable=True),
        sa.Column("memo", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_valuation_notes_user_id", "valuation_notes", ["user_id"])
    op.create_index("ix_valuation_notes_asset_id", "valuation_notes", ["asset_id"])


def downgrade() -> None:
    op.drop_index("ix_valuation_notes_asset_id", table_name="valuation_notes")
    op.drop_index("ix_valuation_notes_user_id", table_name="valuation_notes")
    op.drop_table("valuation_notes")
    with op.batch_alter_table("watch_items") as b:
        b.drop_column("scenarios")
