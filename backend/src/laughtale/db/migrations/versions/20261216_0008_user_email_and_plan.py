"""user email, session version, terms and plan

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("email", sa.String(length=254), nullable=True))
        b.add_column(sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
        b.add_column(sa.Column("terms_agreed_at", sa.DateTime(timezone=True), nullable=True))
        b.add_column(sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))
        b.add_column(sa.Column("plan", sa.String(length=10), nullable=False, server_default="free"))
        b.add_column(sa.Column("plan_until", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_users_email", "users", ["email"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_users_email", table_name="users")
    with op.batch_alter_table("users") as b:
        for c in ("plan_until", "plan", "session_version", "terms_agreed_at", "email_verified_at", "email"):
            b.drop_column(c)
