"""v1.0.1 (BUG-20): xóa thông báo "cần duyệt" đã gửi nhầm cho người không thuộc phạm vi duyệt của tài liệu.

Trước v1.0.0, thông báo yêu cầu mượn mới (borrow.created) và gửi duyệt / rút lại (approval.submit, approval.withdraw)
của tài liệu không thuộc phòng ban nào được gửi cho mọi Kiểm duyệt viên: họ thấy tên tài liệu và ngày mượn dù không
xem, không duyệt được tài liệu. v1.0.0 đã sửa cách chọn người nhận (users.reviewer_ids) nhưng không dọn các thông báo
đã tạo, nên CSDL chuyển từ bản cũ sang vẫn còn. Giữ thông báo của Admin và của người cùng phòng ban với tài liệu (đúng
người nhận theo reviewer_ids); thông báo không gắn tài liệu (tạo trước v0.25) không xác định được nên được giữ.
Chỉ xóa dữ liệu, downgrade không khôi phục.

Revision ID: 0126
Revises: 0125
Create Date: 2026-12-26
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0126"
down_revision: str | None = "0125"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REVIEW_TYPES = ("borrow.created", "approval.submit", "approval.withdraw")


def upgrade() -> None:
    bind = op.get_bind()
    notes = sa.table(
        "notifications",
        sa.column("id", sa.Uuid),
        sa.column("user_id", sa.Uuid),
        sa.column("type", sa.String),
        sa.column("document_id", sa.Uuid),
    )
    docs = sa.table("documents", sa.column("id", sa.Uuid), sa.column("department_id", sa.Integer))
    users = sa.table("users", sa.column("id", sa.Uuid), sa.column("department_id", sa.Integer))
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    user_roles = sa.table("user_roles", sa.column("user_id", sa.Uuid), sa.column("role_id", sa.Integer))

    admins = {
        u
        for (u,) in bind.execute(
            sa.select(user_roles.c.user_id).join(roles, roles.c.id == user_roles.c.role_id).where(roles.c.name == "ADMIN")
        )
    }
    rows = bind.execute(
        sa.select(notes.c.id, notes.c.user_id, docs.c.department_id, users.c.department_id)
        .join(docs, docs.c.id == notes.c.document_id)
        .join(users, users.c.id == notes.c.user_id)
        .where(notes.c.type.in_(REVIEW_TYPES))
    ).all()
    leaked: list[uuid.UUID] = [
        nid
        for nid, user_id, doc_dep, user_dep in rows
        if user_id not in admins and (doc_dep is None or user_dep != doc_dep)
    ]
    for i in range(0, len(leaked), 500):
        bind.execute(sa.delete(notes).where(notes.c.id.in_(leaked[i : i + 500])))


def downgrade() -> None:
    pass  # chỉ dọn dữ liệu nhầm, không khôi phục
