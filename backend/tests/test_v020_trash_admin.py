"""v0.20: Admin xóa vĩnh viễn ngay tài liệu trong thùng rác, dọn sạch thùng rác, xóa nhật ký thao tác thùng rác."""

import uuid
from datetime import timedelta

from sqlalchemy import select

from app.modules.audit.infrastructure.models import AuditLog
from app.modules.documents.infrastructure.models import Document
from app.modules.jobs.infrastructure.models import ProcessingJob
from app.shared.db import SessionLocal, utcnow
from tests.conftest import PASSWORD, make_pdf, run_all_jobs, upload


def _trashed(seed, login, enqueued, name: str) -> str:
    officer = login("officer")
    doc_id = upload(officer, seed["category"].id, make_pdf([name]), f"{name}.pdf").json()["document_id"]
    run_all_jobs(enqueued)
    assert officer.delete(f"/api/documents/{doc_id}").status_code == 204
    return doc_id


def _busy(db, doc_id: str) -> None:
    """Mô phỏng job OCR còn đang chạy (vd. worker xử lý dở) - xóa mềm chỉ dừng job đang chờ."""
    job = db.scalar(select(ProcessingJob).where(ProcessingJob.document_id == uuid.UUID(doc_id)))
    job.status = "processing"
    db.commit()


def _actions(db, *names: str) -> list[AuditLog]:
    """Đọc bằng phiên mới: phiên db của test có thể còn giữ ảnh chụp cũ của SQLite sau khi API ghi."""
    with SessionLocal() as fresh:
        return list(fresh.scalars(select(AuditLog).where(AuditLog.action.in_(names)).order_by(AuditLog.id)).all())


def test_admin_purges_one_document_now(seed, login, db, fake_engine, enqueued):
    doc_id = _trashed(seed, login, enqueued, "a")
    assert login("officer").delete(f"/api/documents/{doc_id}/permanent").status_code == 403
    admin = login("admin")
    assert admin.delete(f"/api/documents/{doc_id}/permanent").status_code == 204
    db.expire_all()
    assert db.get(Document, uuid.UUID(doc_id)) is None
    (log,) = _actions(db, "purge_document_manual")
    assert log.entity_type == "trash" and log.document_id is None and log.state_after["title"] == "a"
    assert admin.delete(f"/api/documents/{doc_id}/permanent").status_code == 404


def test_purge_now_only_for_trashed_and_idle_documents(seed, login, db, enqueued, fake_engine):
    officer, admin = login("officer"), login("admin")
    active = upload(officer, seed["category"].id, make_pdf(["b"]), "b.pdf").json()["document_id"]
    run_all_jobs(enqueued)
    r = admin.delete(f"/api/documents/{active}/permanent")
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_IN_TRASH"
    busy = _trashed(seed, login, enqueued, "c")
    _busy(db, busy)
    r = admin.delete(f"/api/documents/{busy}/permanent")
    assert r.status_code == 409 and r.json()["error"]["code"] == "PURGE_NOT_POSSIBLE"


def test_empty_trash(seed, login, db, fake_engine, enqueued):
    first, second = _trashed(seed, login, enqueued, "d"), _trashed(seed, login, enqueued, "e")
    busy = _trashed(seed, login, enqueued, "f")
    _busy(db, busy)
    assert login("officer").post("/api/documents/trash/empty").status_code == 403
    r = login("admin").post("/api/documents/trash/empty")
    assert r.status_code == 200 and r.json() == {"purged": 2, "skipped": 1}
    db.expire_all()
    assert db.get(Document, uuid.UUID(first)) is None and db.get(Document, uuid.UUID(second)) is None
    assert db.get(Document, uuid.UUID(busy)) is not None  # còn job: thử lại sau
    (log,) = _actions(db, "empty_trash")
    assert log.state_after["purged"] == 2 and {d["title"] for d in log.state_after["documents"]} == {"d", "e"}


def test_clear_trash_logs_requires_password_and_keeps_its_own_trace(seed, login, db, fake_engine, enqueued):
    old_doc = _trashed(seed, login, enqueued, "g")
    _trashed(seed, login, enqueued, "h")
    login("officer").post(f"/api/documents/{old_doc}/restore")
    old_id = _actions(db, "delete_document")[0].id
    db.get(AuditLog, old_id).created_at = utcnow() - timedelta(days=40)
    db.commit()
    admin = login("admin")
    url = "/api/audit/trash-logs/clear"
    assert login("officer").post(url, json={"current_password": PASSWORD}).status_code == 403
    wrong = admin.post(url, json={"current_password": "sai"})
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "WRONG_PASSWORD"

    r = admin.post(url, json={"older_than_days": 30, "current_password": PASSWORD})
    assert r.status_code == 200 and r.json() == {"deleted": 1}  # chỉ dòng cũ hơn 30 ngày
    assert len(_actions(db, "delete_document", "restore_document")) == 2

    r = admin.post(url, json={"older_than_days": 0, "current_password": PASSWORD})
    assert r.json() == {"deleted": 2}
    assert _actions(db, "delete_document", "restore_document") == []
    traces = [log for log in _actions(db, "clear_trash_logs") if log.result == "success"]
    assert [t.state_after["deleted"] for t in traces] == [1, 2]  # dấu vết lượt xóa luôn còn
    assert admin.post(url, json={"older_than_days": 5000, "current_password": PASSWORD}).status_code == 422
