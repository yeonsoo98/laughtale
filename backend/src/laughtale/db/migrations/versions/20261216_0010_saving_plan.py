"""saving plan

매달 적립 계획 (계좌별 월 납입액) 저장 칸.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tax_profiles", sa.Column("plan", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("tax_profiles", "plan")
