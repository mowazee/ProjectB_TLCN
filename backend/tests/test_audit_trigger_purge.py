"""Trigger append-only của audit_logs (migration 0001, sửa ở 0121) với các tác vụ dọn hợp lệ - chỉ chạy trên PostgreSQL.

Lỗi production: trigger chặn mọi DELETE nên xóa vĩnh viễn tài liệu (thùng rác tự dọn, Admin "Xóa ngay", "Dọn sạch") và
dọn audit quá hạn đều lỗi; test thường tạo bảng bằng create_all (không có trigger) nên không phát hiện. Ở đây cài đúng
trigger của migration rồi chạy các luồng đó. CI backend chạy trên PostgreSQL; SQLite (dev) bỏ qua.
"""

import importlib.util
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.modules.audit.infrastructure.models import AuditLog
from app.modules.documents.application.purge import purge_expired
from app.modules.documents.infrastructure.models import Document
from app.modules.settings.application.retention import purge_audit
from app.shared.db import SessionLocal, engine, utcnow
from tests.conftest import make_pdf, run_all_jobs, upload

pytestmark = pytest.mark.skipif(engine.dialect.name != "postgresql", reason="trigger chỉ có trên PostgreSQL")

_spec = importlib.util.spec_from_file_location(
    "m0121", Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0121_audit_purge_flag.py"
)
m0121 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m0121)


@pytest.fixture
def append_only_trigger():
    with engine.begin() as conn:
        conn.execute(text(m0121.AUDIT_APPEND_ONLY_SQL))
        conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_logs_append_only ON audit_logs"))
        conn.execute(
            text(
                "CREATE TRIGGER trg_audit_logs_append_only BEFORE UPDATE OR DELETE ON audit_logs "
                "FOR EACH ROW EXECUTE FUNCTION fn_audit_logs_append_only()"
            )
        )
    yield


def _trashed(seed, login, enqueued, name: str) -> str:
    c = login("officer")
    doc_id = upload(c, seed["category"].id, make_pdf([name]), f"{name}.pdf").json()["document_id"]
    run_all_jobs(enqueued)
    assert c.delete(f"/api/documents/{doc_id}").status_code == 204
    return doc_id


def test_trigger_still_blocks_ad_hoc_changes(seed, login, enqueued, fake_engine, append_only_trigger):
    _trashed(seed, login, enqueued, "a")
    with SessionLocal() as s:
        with pytest.raises(DBAPIError, match="append-only"):
            s.execute(text("DELETE FROM audit_logs"))
        s.rollback()
        with pytest.raises(DBAPIError, match="append-only"):
            s.execute(text("UPDATE audit_logs SET action = 'sua'"))
        s.rollback()


def test_delete_now_and_empty_trash_work_with_trigger(seed, login, db, enqueued, fake_engine, append_only_trigger):
    first, second = _trashed(seed, login, enqueued, "b"), _trashed(seed, login, enqueued, "c")
    admin = login("admin")
    assert admin.delete(f"/api/documents/{first}/permanent").status_code == 204
    with SessionLocal() as s:
        assert s.scalar(select(AuditLog).where(AuditLog.document_id == uuid.UUID(first))) is None
        s.get(Document, uuid.UUID(second)).deleted_at = utcnow() - timedelta(days=40)
        s.commit()
    r = admin.post("/api/documents/trash/empty")
    assert r.status_code == 200
    assert r.json()["purged_expired"] == 1


def test_scheduled_purges_work_with_trigger(seed, login, enqueued, fake_engine, append_only_trigger):
    expired = _trashed(seed, login, enqueued, "d")
    with SessionLocal() as s:
        s.get(Document, uuid.UUID(expired)).deleted_at = utcnow() - timedelta(days=40)
        s.execute(text("ALTER TABLE audit_logs DISABLE TRIGGER trg_audit_logs_append_only"))
        s.execute(text("UPDATE audit_logs SET created_at = now() - interval '4000 days' WHERE document_id IS NULL"))
        s.execute(text("ALTER TABLE audit_logs ENABLE TRIGGER trg_audit_logs_append_only"))
        s.commit()
    assert purge_expired() == 1  # thùng rác tự dọn (trước đây lỗi mỗi giờ)
    assert purge_audit() >= 1  # dọn audit quá hạn (trước đây lỗi từ v0.13)
