"""v0.22: lý do từ chối yêu cầu mượn (Kiểm duyệt viên nhập khi từ chối, người mượn xem được).

Revision ID: 0122
Revises: 0121
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0122"
down_revision: str | None = "0121"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("borrow_requests") as batch:
        batch.add_column(sa.Column("reject_reason", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("borrow_requests") as batch:
        batch.drop_column("reject_reason")
