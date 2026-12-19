"""v0.25: thông báo gắn tài liệu (notifications.document_id) - tài liệu bị xóa thì thông báo liên quan bị xóa theo.

Thông báo cũ lấy document_id từ link_url dạng /documents/{id}; sau đó xóa thông báo của tài liệu đang trong thùng rác
hoặc đã xóa vĩnh viễn. Thông báo cũ trỏ tới /reviews, /borrow-requests không biết tài liệu nên được giữ.
Đọc bằng Python rồi cập nhật theo tham số kiểu Uuid vì cột uuid khác kiểu giữa PostgreSQL và SQLite (như 0123).

Revision ID: 0124
Revises: 0123
Create Date: 2026-12-19
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0124"
down_revision: str | None = "0123"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREFIX = "/documents/"


def upgrade() -> None:
    with op.batch_alter_table("notifications") as batch:
        batch.add_column(sa.Column("document_id", sa.Uuid(), nullable=True))
        batch.create_index("ix_notifications_document_id", ["document_id"])
    _backfill_and_clean()


def _backfill_and_clean() -> None:
    bind = op.get_bind()
    notes = sa.table(
        "notifications", sa.column("id", sa.Uuid), sa.column("link_url", sa.String), sa.column("document_id", sa.Uuid)
    )
    docs = sa.table("documents", sa.column("id", sa.Uuid), sa.column("lifecycle_status", sa.String))
    linked: dict[uuid.UUID, uuid.UUID] = {}
    for nid, link in bind.execute(sa.select(notes.c.id, notes.c.link_url).where(notes.c.link_url.like(f"{PREFIX}%"))):
        try:
            linked[nid] = uuid.UUID(link[len(PREFIX) :].split("/")[0].split("?")[0])
        except ValueError:
            continue
    if not linked:
        return
    alive = {
        d
        for (d,) in bind.execute(
            sa.select(docs.c.id).where(docs.c.id.in_(set(linked.values())), docs.c.lifecycle_status != "deleted")
        )
    }
    gone = [nid for nid, d in linked.items() if d not in alive]
    keep = [(nid, d) for nid, d in linked.items() if d in alive]
    for i in range(0, len(gone), 500):
        bind.execute(sa.delete(notes).where(notes.c.id.in_(gone[i : i + 500])))
    if keep:
        bind.execute(
            sa.update(notes).where(notes.c.id == sa.bindparam("nid")).values(document_id=sa.bindparam("did")),
            [{"nid": nid, "did": d} for nid, d in keep],
        )


def downgrade() -> None:
    with op.batch_alter_table("notifications") as batch:
        batch.drop_index("ix_notifications_document_id")
        batch.drop_column("document_id")
