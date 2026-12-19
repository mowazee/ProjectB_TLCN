"""Thùng rác (v0.20-v0.21): Admin "Xóa ngay", nhật ký tài liệu đã xóa vĩnh viễn, "Dọn sạch thùng rác", tự xóa nhật ký."""

import uuid
from datetime import timedelta

from sqlalchemy import select

from app.modules.audit.infrastructure.models import AuditLog
from app.modules.documents.application.purge import purge_expired
from app.modules.documents.infrastructure.models import Document, TrashEntry
from app.modules.jobs.infrastructure.models import ProcessingJob
from app.shared.db import SessionLocal, utcnow
from tests.conftest import make_pdf, run_all_jobs, upload

ENTRIES = "/api/documents/trash/entries"


def _trashed(seed, login, enqueued, name: str, user: str = "officer") -> str:
    client = login(user)
    doc_id = upload(client, seed["category"].id, make_pdf([name]), f"{name}.pdf").json()["document_id"]
    run_all_jobs(enqueued)
    assert client.delete(f"/api/documents/{doc_id}").status_code == 204
    return doc_id


def _age(db, doc_id: str, days: int) -> None:
    """Đẩy ngày xóa về quá khứ (mặc định giữ trong thùng rác 30 ngày)."""
    db.get(Document, uuid.UUID(doc_id)).deleted_at = utcnow() - timedelta(days=days)
    db.commit()


def _busy(db, doc_id: str, minutes_ago: int = 1) -> None:
    """Job OCR đang chạy (bắt đầu minutes_ago phút trước) - xóa mềm chỉ dừng job đang chờ."""
    job = db.scalar(select(ProcessingJob).where(ProcessingJob.document_id == uuid.UUID(doc_id)))
    job.status, job.started_at = "processing", utcnow() - timedelta(minutes=minutes_ago)
    db.commit()


def _fresh(model, *where):
    with SessionLocal() as s:
        return list(s.scalars(select(model).where(*where)).all())


def test_delete_now_keeps_entry_marked_manual(seed, login, db, fake_engine, enqueued):
    doc_id = _trashed(seed, login, enqueued, "a")
    assert login("officer").delete(f"/api/documents/{doc_id}/permanent").status_code == 403
    admin = login("admin")
    assert admin.delete(f"/api/documents/{doc_id}/permanent").status_code == 204
    assert _fresh(Document, Document.id == uuid.UUID(doc_id)) == []
    (entry,) = admin.get(ENTRIES).json()["items"]
    assert entry["title"] == "a"
    assert entry["reason"] == "manual"
    assert entry["purged_by"] == "Quản trị"
    assert entry["restore_deadline"] is not None  # hạn khôi phục lẽ ra còn (xóa trước hạn)
    assert login("officer").get(ENTRIES).json()["total"] == 1  # người tải lên vẫn thấy nhật ký
    assert login("officerb").get(ENTRIES).json()["total"] == 0  # phòng ban khác không thấy
    assert _fresh(AuditLog, AuditLog.action == "purge_document_manual")[0].entity_type == "trash"


def test_delete_now_only_for_trashed_and_idle_documents(seed, login, db, enqueued, fake_engine):
    officer, admin = login("officer"), login("admin")
    active = upload(officer, seed["category"].id, make_pdf(["b"]), "b.pdf").json()["document_id"]
    run_all_jobs(enqueued)
    r = admin.delete(f"/api/documents/{active}/permanent")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "NOT_IN_TRASH"
    busy = _trashed(seed, login, enqueued, "c")
    _busy(db, busy)
    r = admin.delete(f"/api/documents/{busy}/permanent")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PURGE_NOT_POSSIBLE"


def test_expired_purge_leaves_expired_entry_and_stale_job_does_not_block(seed, login, db, fake_engine, enqueued):
    expired, stuck, pending = (_trashed(seed, login, enqueued, n) for n in ("d", "e", "f"))
    _age(db, expired, 40)
    _age(db, stuck, 40)
    _busy(db, stuck, minutes_ago=24 * 60)  # job treo từ hôm qua (worker chết) - trước đây chặn dọn mãi mãi
    assert purge_expired() == 2
    assert {str(d.id) for d in _fresh(Document)} == {pending}  # còn hạn khôi phục: giữ nguyên
    assert {e.title: e.reason for e in _fresh(TrashEntry)} == {"d": "expired", "e": "expired"}


def test_empty_trash_clears_entries_and_expired_but_keeps_restorable(seed, login, db, fake_engine, enqueued):
    restorable = _trashed(seed, login, enqueued, "g")
    manual = _trashed(seed, login, enqueued, "h")
    lingering = _trashed(seed, login, enqueued, "i")
    admin = login("admin")
    admin.delete(f"/api/documents/{manual}/permanent")  # 1 dòng nhật ký "manual"
    _age(db, lingering, 40)  # quá hạn nhưng chưa tới lượt dọn tự động
    assert login("officer").post("/api/documents/trash/empty").status_code == 403
    r = admin.post("/api/documents/trash/empty")
    assert r.status_code == 200
    assert r.json() == {"purged_expired": 1, "cleared": 2}
    assert {str(d.id) for d in _fresh(Document)} == {restorable}
    assert admin.get(ENTRIES).json()["total"] == 0
    (log,) = _fresh(AuditLog, AuditLog.action == "empty_trash")
    assert log.state_after == {"purged_expired": 1, "cleared_entries": 2}


def test_trash_log_retention_setting_auto_deletes_old_entries(seed, login, db, fake_engine, enqueued):
    admin = login("admin")
    assert admin.get("/api/admin/settings").json()["trash_log_retention_days"] == 30
    assert admin.put("/api/admin/settings", json={"trash_log_retention_days": 0}).status_code == 422
    assert admin.put("/api/admin/settings", json={"trash_log_retention_days": 7}).status_code == 200
    old, recent = _trashed(seed, login, enqueued, "j"), _trashed(seed, login, enqueued, "k")
    admin.delete(f"/api/documents/{old}/permanent")
    admin.delete(f"/api/documents/{recent}/permanent")
    with SessionLocal() as s:
        entry = s.scalar(select(TrashEntry).where(TrashEntry.title == "j"))
        entry.purged_at = utcnow() - timedelta(days=8)
        s.commit()
    purge_expired()
    assert [e["title"] for e in admin.get(ENTRIES).json()["items"]] == ["k"]


# ---------------------------------------------------------------- v0.21.1: thứ tự an toàn (CSDL trước, file sau)
def _storage_key(doc_id: str) -> str:
    return _fresh(Document, Document.id == uuid.UUID(doc_id))[0].storage_key


def test_db_failure_keeps_document_and_files(seed, login, enqueued, fake_engine, monkeypatch):
    """Lỗi ở bước CSDL (vd. trigger append-only trên production): không xóa file, không để lại nhật ký giả."""
    from app.modules.documents.application import purge as purge_mod
    from app.shared.storage import get_storage

    doc_id = _trashed(seed, login, enqueued, "m")
    key = _storage_key(doc_id)

    def boom(db, document_id):
        raise RuntimeError("audit_logs chỉ cho phép thêm mới (append-only)")

    monkeypatch.setattr(purge_mod, "delete_for_document", boom)
    r = login("admin").delete(f"/api/documents/{doc_id}/permanent")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PURGE_NOT_POSSIBLE"
    assert _fresh(Document, Document.id == uuid.UUID(doc_id))  # tài liệu còn
    assert get_storage().exists(key)  # file còn nguyên (trước đây đã bị xóa)
    assert _fresh(TrashEntry) == []
    assert _fresh(AuditLog, AuditLog.document_id == uuid.UUID(doc_id))  # nhật ký tài liệu còn


def test_storage_failure_rolls_back_database(seed, login, enqueued, fake_engine, monkeypatch):
    from app.shared.storage import LocalStorage

    doc_id = _trashed(seed, login, enqueued, "n")

    def boom(self, prefix):
        raise OSError("ổ đĩa lỗi")

    monkeypatch.setattr(LocalStorage, "delete_prefix", boom)
    r = login("admin").delete(f"/api/documents/{doc_id}/permanent")
    assert r.status_code == 409
    assert _fresh(Document, Document.id == uuid.UUID(doc_id))
    assert _fresh(TrashEntry) == []
    assert _fresh(AuditLog, AuditLog.document_id == uuid.UUID(doc_id))  # rollback: nhật ký không mất


def test_one_failing_document_does_not_stop_scheduled_purge(seed, login, db, enqueued, fake_engine, monkeypatch):
    from app.modules.documents.application import purge as purge_mod

    bad, good = _trashed(seed, login, enqueued, "p"), _trashed(seed, login, enqueued, "q")
    _age(db, bad, 40)
    _age(db, good, 40)
    real = purge_mod.delete_for_document

    def flaky(session, document_id):
        if str(document_id) == bad:
            raise RuntimeError("lỗi CSDL")
        return real(session, document_id)

    monkeypatch.setattr(purge_mod, "delete_for_document", flaky)
    assert purge_expired() == 1
    assert {str(d.id) for d in _fresh(Document)} == {bad}  # tài liệu lỗi giữ lại để thử lượt sau
    assert [e.title for e in _fresh(TrashEntry)] == ["q"]
