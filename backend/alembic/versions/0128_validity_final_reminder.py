"""v1.2.0 (FR-19): ngày hết hạn đã được nhắc lần cuối (còn 1 ngày), tách khỏi lần nhắc đầu (còn 7 ngày).

Revision ID: 0128
Revises: 0127
Create Date: 2027-01-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0128"
down_revision: str | None = "0127"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("validity_final_reminded_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "validity_final_reminded_on")
