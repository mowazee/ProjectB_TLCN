"""v1.0.1 - BUG-20: migration 0126 xóa thông báo "cần duyệt" đã gửi nhầm (tạo trước bản sửa ở v1.0.0)."""

import importlib.util
import uuid
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import select

from app.modules.notifications.infrastructure.models import Notification
from app.shared.db import engine
from tests.conftest import make_pdf, upload

_spec = importlib.util.spec_from_file_location(
    "m0126", Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0126_purge_leaked_review_notifications.py"
)
m0126 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m0126)


def _run_migration() -> None:
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        m0126.upgrade()


def test_purge_leaked_review_notifications(seed, login, db):
    admin, officer = login("admin"), login("officer")
    no_dep = upload(admin, seed["category"].id, make_pdf(["A"]), "a.pdf", title="TEST_khong phong ban")
    dep_a = upload(officer, seed["category"].id, make_pdf(["B"]), "b.pdf", title="TEST_phong A")
    doc_none, doc_a = uuid.UUID(no_dep.json()["document_id"]), uuid.UUID(dep_a.json()["document_id"])
    approver, officer_b, admin_id = seed["approver"].id, seed["officer_b"].id, seed["admin"].id

    def note(user_id, kind, doc):
        n = Notification(user_id=user_id, title="t", message="m", type=kind, document_id=doc)
        db.add(n)
        return n

    leaked = [
        note(approver, "borrow.created", doc_none),  # tài liệu không thuộc phòng ban nào: chỉ Admin được nhận
        note(approver, "approval.submit", doc_none),
        note(officer_b, "borrow.created", doc_a),  # khác phòng ban của tài liệu
    ]
    kept = [
        note(admin_id, "borrow.created", doc_none),  # Admin luôn đúng người nhận
        note(approver, "borrow.created", doc_a),  # Kiểm duyệt viên cùng phòng ban
        note(approver, "borrow.approved", doc_none),  # loại thông báo khác: không đụng tới
        note(approver, "borrow.created", None),  # không gắn tài liệu (trước v0.25): không xác định được
    ]
    db.commit()
    leaked_ids, kept_ids = {n.id for n in leaked}, {n.id for n in kept}

    _run_migration()

    db.expire_all()
    remaining = set(db.scalars(select(Notification.id)).all())
    assert not leaked_ids & remaining
    assert kept_ids <= remaining
