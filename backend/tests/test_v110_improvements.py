"""v1.1.0: không xóa tài liệu chờ duyệt / chờ xuất bản, khôi phục về Nháp, trả lại từ Đã duyệt, danh sách tài liệu
theo phòng ban và người tải lên ở trang Thống kê."""

import csv
import io
from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select, update

from app.modules.audit.infrastructure.models import AuditLog
from app.modules.documents.domain.lifecycle import ApprovalStatus, LifecycleStatus
from app.modules.documents.infrastructure.models import Document
from app.shared.db import utcnow
from tests.conftest import VALID, make_pdf, upload

F = "workflow,notifications"


def _act(c, doc_id, action, **body):
    return c.post(f"/api/documents/{doc_id}/approval/{action}", json=body)


def _submitted(seed, owner, title="A"):
    doc_id = upload(owner, seed["category"].id, make_pdf([title]), f"{title}.pdf", title=title).json()["document_id"]
    assert _act(owner, doc_id, "submit", **VALID).status_code == 200
    return doc_id


def test_pending_and_approved_documents_cannot_be_deleted_even_by_admin(seed, login, db):
    owner, approver, admin = (login(u, features=F) for u in ("officer", "approver", "admin"))
    doc_id = _submitted(seed, owner)
    url = f"/api/documents/{doc_id}"
    r = admin.delete(url)
    assert r.status_code == 403
    assert "chờ duyệt" in r.json()["error"]["message"]
    assert "delete" not in admin.get(url).json()["permissions"]
    assert _act(approver, doc_id, "approve", **VALID).status_code == 200
    r = admin.delete(url)
    assert r.status_code == 403
    assert "chờ xuất bản" in r.json()["error"]["message"]
    # lối ra: trả lại từ Đã duyệt (bắt buộc ghi chú) -> Nháp -> xóa được
    assert _act(approver, doc_id, "return").status_code == 422
    assert _act(owner, doc_id, "return", comments="x").status_code == 403
    assert _act(approver, doc_id, "return", comments="Duyệt nhầm").json()["approval_status"] == "draft"
    doc = owner.get(url).json()
    assert doc["marks"][0]["label"] == "Trả lại – Chưa xuất bản"
    assert doc["marks"][0]["note"] == "Duyệt nhầm"
    assert admin.delete(url).status_code == 204


def test_unpublished_document_restored_as_draft(seed, login, db):
    owner, approver, admin = (login(u, features=F) for u in ("officer", "approver", "admin"))
    doc_id = _submitted(seed, owner)
    for action in ("approve", "publish", "unpublish"):
        assert _act(approver, doc_id, action, **(VALID if action == "approve" else {})).status_code == 200
    assert admin.delete(f"/api/documents/{doc_id}").status_code == 204
    r = admin.post(f"/api/documents/{doc_id}/restore")
    assert r.status_code == 200
    assert r.json()["approval_status"] == "draft"
    last = owner.get(f"/api/documents/{doc_id}/approvals").json()[-1]
    assert last["action"] == "restore"
    assert "Đã hủy xuất bản" in last["comments"]
    assert _act(owner, doc_id, "submit", **VALID).status_code == 200  # gửi duyệt lại được


@pytest.mark.parametrize("old", ["pending_review", "approved"])
def test_document_already_in_trash_leaves_review_queue_on_restore(seed, login, db, old):
    """Tài liệu bị xóa ở bản cũ khi còn Chờ duyệt / Đã duyệt: khôi phục không quay lại hàng chờ."""
    owner, approver = login("officer", features=F), login("approver", features=F)
    doc_id = _submitted(seed, owner)
    db.execute(
        update(Document)
        .where(Document.id == UUID(doc_id))
        .values(approval_status=ApprovalStatus(old), lifecycle_status=LifecycleStatus.DELETED, deleted_at=utcnow())
    )
    db.commit()
    assert owner.post(f"/api/documents/{doc_id}/restore").json()["approval_status"] == "draft"
    assert approver.get("/api/reviews", params={"status": old}).json()["total"] == 0
    db.rollback()
    log = db.scalar(select(AuditLog).where(AuditLog.action == "restore_document"))
    assert log.state_before["approval_status"] == old
    assert log.state_after["approval_status"] == "draft"


def test_restoring_a_draft_adds_no_history(seed, login):
    owner = login("officer", features=F)
    doc_id = upload(owner, seed["category"].id, make_pdf(["a"]), "a.pdf").json()["document_id"]
    assert owner.delete(f"/api/documents/{doc_id}").status_code == 204
    assert owner.post(f"/api/documents/{doc_id}/restore").status_code == 200
    assert owner.get(f"/api/documents/{doc_id}/approvals").json() == []


def test_list_and_csv_by_department_user_and_time(seed, login, db):
    a, b, admin = login("officer"), login("officerb"), login("admin")
    upload(a, seed["category"].id, make_pdf(["a"]), "a.pdf", title="=1+1")
    old = upload(a, seed["category"].id, make_pdf(["b"]), "b.pdf", title="Cũ").json()["document_id"]
    upload(b, seed["category"].id, make_pdf(["c"]), "c.pdf", title="Phòng B")
    gone = upload(a, seed["category"].id, make_pdf(["d"]), "d.pdf", title="Đã xóa").json()["document_id"]
    assert a.delete(f"/api/documents/{gone}").status_code == 204
    db.execute(update(Document).where(Document.id == UUID(old)).values(created_at=utcnow() - timedelta(days=100)))
    db.commit()
    docs = {d["title"]: d for d in admin.get("/api/documents").json()["items"]}
    owner_a, dep_a = docs["=1+1"]["owner"]["id"], docs["=1+1"]["department_id"]
    dep_b = docs["Phòng B"]["department_id"]

    def titles(**q):
        return {d["title"] for d in admin.get("/api/documents", params=q).json()["items"]}

    since = str((utcnow() - timedelta(days=5)).date())
    until = str((utcnow() + timedelta(days=1)).date())
    assert titles(owner_id=owner_a) == {"=1+1", "Cũ"}
    assert titles(owner_id=owner_a, date_from=since) == {"=1+1"}
    assert titles(department_id=dep_b) == {"Phòng B"}
    # lọc không mở rộng phạm vi xem của người không phải Admin
    assert a.get("/api/documents", params={"department_id": dep_b}).json()["total"] == 0

    url = "/api/admin/analytics/documents.csv"
    assert a.get(url).status_code == 403
    r = admin.get(url, params={"from": since, "to": until, "department_id": dep_a})
    assert r.status_code == 200
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows[0][0] == "Tên tài liệu"
    assert [x[0] for x in rows[1:]] == ["'=1+1"]  # không thành công thức khi mở bằng Excel
    db.rollback()
    log = db.scalar(select(AuditLog).where(AuditLog.action == "export_analytics"))
    assert log.state_after["rows"] == 1
    assert admin.get(url, params={"from": until, "to": since}).status_code == 422
