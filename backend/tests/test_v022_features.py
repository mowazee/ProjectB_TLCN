"""v0.22: nhãn "Trả lại – Hủy xuất bản" (mục 4) và đổi danh mục khi duyệt (mục 6).

Lý do từ chối mượn (mục 3) và quyền sửa vị trí kho sau xuất bản (mục 5): tests/test_p2_borrowing.py.
"""

from app.modules.categories.infrastructure.models import Category
from tests.conftest import VALID, make_pdf, upload

F = "workflow,notifications"


def _doc(c, seed, title):
    return upload(c, seed["category"].id, make_pdf([title]), "a.pdf", title=title).json()["document_id"]


def _act(c, doc_id, action, **body):
    return c.post(f"/api/documents/{doc_id}/approval/{action}", json=body)


def test_returned_after_unpublish_mark_and_filter(seed, login):
    officer = login("officer", features=F)
    approver = login("approver", features=F)
    doc_id = _doc(officer, seed, "Trả lại")
    other = _doc(officer, seed, "Nháp mới")
    assert _act(officer, doc_id, "submit", **VALID).status_code == 200
    for a in ("approve", "publish", "unpublish"):
        assert _act(approver, doc_id, a).status_code == 200
    assert officer.get(f"/api/documents/{doc_id}").json()["marks"] == []
    assert _act(approver, doc_id, "return", comments="Bổ sung số hiệu").status_code == 200

    got = officer.get(f"/api/documents/{doc_id}").json()
    assert got["approval_status"] == "draft"
    assert got["marks"] == [
        {"code": "returned_unpublished", "label": "Trả lại – Hủy xuất bản", "note": "Bổ sung số hiệu"}
    ]
    assert officer.get(f"/api/documents/{other}").json()["marks"] == []
    marked = officer.get("/api/documents", params={"mark": "returned_unpublished"}).json()
    assert [d["id"] for d in marked["items"]] == [doc_id]
    assert officer.get("/api/documents", params={"mark": "khong_co"}).json()["total"] == 0

    # Gửi duyệt lại -> nhãn tự mất
    assert _act(officer, doc_id, "submit", **VALID).status_code == 200
    assert officer.get(f"/api/documents/{doc_id}").json()["marks"] == []
    assert officer.get("/api/documents", params={"mark": "returned_unpublished"}).json()["total"] == 0


def test_marks_absent_when_workflow_off(seed, login):
    officer = login("officer", features="")
    doc_id = _doc(officer, seed, "Không bật duyệt")
    assert officer.get(f"/api/documents/{doc_id}").json()["marks"] == []
    assert officer.get("/api/documents", params={"mark": "returned_unpublished"}).json()["total"] == 0


def test_approve_can_change_category_in_same_transaction(seed, login, db):
    officer = login("officer", features=F)
    approver = login("approver", features=F)
    doc_id = _doc(officer, seed, "Đổi danh mục")
    assert _act(officer, doc_id, "submit", **VALID).status_code == 200
    new_cat = Category(name="Công văn đến", code="CV-DEN", is_active=True)
    db.add(new_cat)
    db.commit()

    bad = _act(approver, doc_id, "approve", category_id=999999)
    assert bad.status_code == 422
    still = officer.get(f"/api/documents/{doc_id}").json()
    assert still["approval_status"] == "pending_review"
    assert still["category"]["id"] == seed["category"].id

    assert _act(approver, doc_id, "approve", category_id=new_cat.id).status_code == 200
    got = officer.get(f"/api/documents/{doc_id}").json()
    assert got["approval_status"] == "approved"
    assert got["category"]["id"] == new_cat.id
    assert got["category_source"] == "user"


def test_document_list_filters_by_upload_date(seed, login, db):
    import uuid
    from datetime import UTC, datetime

    from app.modules.documents.infrastructure.models import Document

    officer = login("officer")
    old = _doc(officer, seed, "Năm ngoái")
    new = _doc(officer, seed, "Năm nay")
    db.rollback()
    db.get(Document, uuid.UUID(old)).created_at = datetime(2025, 6, 30, 18, 0, tzinfo=UTC)  # 01/07/2025 giờ VN
    db.get(Document, uuid.UUID(new)).created_at = datetime(2026, 3, 1, 3, 0, tzinfo=UTC)
    db.commit()

    def ids(**params):
        return {d["id"] for d in officer.get("/api/documents", params=params).json()["items"]}

    assert {old, new} <= ids()
    assert ids(date_from="2026-01-01", date_to="2026-12-31") == {new}
    assert ids(date_from="2025-07-01", date_to="2025-07-01") == {old}  # theo giờ Việt Nam
    assert ids(date_to="2025-06-30") == set()
    r = officer.get("/api/documents", params={"date_from": "2026-02-01", "date_to": "2026-01-01"})
    assert r.status_code == 422
