"""v1.1.0: document_approvals.action nhận thêm "restore" (khôi phục từ thùng rác đưa tài liệu về Nháp).

Revision ID: 0127
Revises: 0126
Create Date: 2027-01-01
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0127"
down_revision: str | None = "0126"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "ck_document_approvals_action"
OLD = "action IN ('submit', 'approve', 'reject', 'publish', 'unpublish', 'withdraw', 'return')"
NEW = "action IN ('submit', 'approve', 'reject', 'publish', 'unpublish', 'withdraw', 'return', 'restore')"


def upgrade() -> None:
    with op.batch_alter_table("document_approvals") as batch:
        batch.drop_constraint(NAME, type_="check")
        batch.create_check_constraint(NAME, NEW)


def downgrade() -> None:
    op.execute("DELETE FROM document_approvals WHERE action = 'restore'")
    with op.batch_alter_table("document_approvals") as batch:
        batch.drop_constraint(NAME, type_="check")
        batch.create_check_constraint(NAME, OLD)
