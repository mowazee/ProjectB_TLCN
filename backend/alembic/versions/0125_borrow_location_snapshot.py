"""v1.0.0 (BUG-49): lưu vị trí kho của hồ sơ vào từng lượt mượn (borrow_requests.storage_location).

Trước đây danh sách phiếu mượn luôn hiện vị trí HIỆN TẠI của hồ sơ, nên đổi kho làm sai lịch sử các lượt cũ.
Cột mới giữ nhãn "mã - tên" lúc duyệt (lượt chờ duyệt vẫn hiện vị trí hiện tại). Lượt cũ (đã duyệt/trả/từ chối)
được dựng lại từ nhật ký set_storage_location: vị trí sau lần đổi gần nhất trước thời điểm quyết định; chưa đổi
lần nào trước đó thì lấy vị trí trước lần đổi đầu tiên; không có nhật ký thì lấy vị trí hiện tại.

Revision ID: 0125
Revises: 0124
Create Date: 2026-12-25
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0125"
down_revision: str | None = "0124"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("borrow_requests") as batch:
        batch.add_column(sa.Column("storage_location", sa.String(220), nullable=True))
    _backfill()


def _utc(v: datetime | None) -> datetime | None:
    if v is None:
        return None
    return v if v.tzinfo else v.replace(tzinfo=UTC)


def _loc_id(state: Any) -> int | None:
    if isinstance(state, dict) and isinstance(state.get("storage_location_id"), int):
        return int(state["storage_location_id"])
    return None


def _backfill() -> None:
    bind = op.get_bind()
    reqs = sa.table(
        "borrow_requests",
        sa.column("id", sa.Uuid),
        sa.column("document_id", sa.Uuid),
        sa.column("status", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("decided_at", sa.DateTime(timezone=True)),
        sa.column("storage_location", sa.String),
    )
    docs = sa.table("documents", sa.column("id", sa.Uuid), sa.column("storage_location_id", sa.Integer))
    locs = sa.table("storage_locations", sa.column("id", sa.Integer), sa.column("code"), sa.column("name"))
    logs = sa.table(
        "audit_logs",
        sa.column("document_id", sa.Uuid),
        sa.column("action", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("state_before", sa.JSON),
        sa.column("state_after", sa.JSON),
    )
    rows = list(
        bind.execute(
            sa.select(reqs.c.id, reqs.c.document_id, reqs.c.created_at, reqs.c.decided_at).where(
                reqs.c.status != "pending"
            )
        )
    )
    if not rows:
        return
    doc_ids = {r.document_id for r in rows}
    labels = {i: f"{c} - {n}" for i, c, n in bind.execute(sa.select(locs.c.id, locs.c.code, locs.c.name))}
    current = dict(
        bind.execute(sa.select(docs.c.id, docs.c.storage_location_id).where(docs.c.id.in_(doc_ids))).all()
    )
    history: dict[Any, list[tuple[datetime, int | None, int | None]]] = {}
    for d, at, before, after in bind.execute(
        sa.select(logs.c.document_id, logs.c.created_at, logs.c.state_before, logs.c.state_after)
        .where(logs.c.action == "set_storage_location", logs.c.document_id.in_(doc_ids))
        .order_by(logs.c.created_at)
    ):
        history.setdefault(d, []).append((_utc(at) or datetime.min.replace(tzinfo=UTC), _loc_id(before), _loc_id(after)))
    updates = []
    for r in rows:
        at = _utc(r.decided_at) or _utc(r.created_at)
        changes = history.get(r.document_id, [])
        loc_id = current.get(r.document_id)
        if changes and at is not None:
            earlier = [c for c in changes if c[0] <= at]
            loc_id = earlier[-1][2] if earlier else changes[0][1]
        if loc_id in labels:
            updates.append({"rid": r.id, "label": labels[loc_id]})
    if updates:
        bind.execute(
            sa.update(reqs).where(reqs.c.id == sa.bindparam("rid")).values(storage_location=sa.bindparam("label")),
            updates,
        )


def downgrade() -> None:
    with op.batch_alter_table("borrow_requests") as batch:
        batch.drop_column("storage_location")
