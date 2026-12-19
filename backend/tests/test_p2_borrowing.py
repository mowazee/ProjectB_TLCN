"""P2-07 mượn hồ sơ (UC-11, UC-16) + kho lưu trữ + thông báo."""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select

from app.modules.audit.infrastructure.models import AuditLog
from app.modules.borrowing.application.requests import remind_overdue
from app.modules.borrowing.infrastructure.models import BorrowRequest
from tests.conftest import VALID, make_pdf, upload

F = "borrowing,notifications"
D = date.today()


def _setup(seed, login):
    admin = login("admin", features=F)
    loc = admin.post("/api/storage-locations", json={"name": "Kho A - Kệ 1", "code": "kho-a1"}).json()
    officer = login("officer", features=F)
    doc_id = upload(officer, seed["category"].id, make_pdf(["Ho so"]), "hs.pdf", title="Hồ sơ 1").json()["document_id"]
    return admin, officer, loc, doc_id


def _req(client, doc_id, start: int, end: int):
    return client.post(
        "/api/borrow-requests",
        json={
            "document_id": doc_id,
            "from_date": str(D + timedelta(days=start)),
            "to_date": str(D + timedelta(days=end)),
            "purpose": "Đối chiếu",
        },
    )


def test_storage_locations_admin_only(seed, login):
    admin, officer, loc, _ = _setup(seed, login)
    assert loc["code"] == "KHO-A1"
    assert officer.post("/api/storage-locations", json={"name": "X", "code": "X"}).status_code == 403
    assert admin.post("/api/storage-locations", json={"name": "Y", "code": "kho-a1"}).status_code == 409
    assert admin.patch(f"/api/storage-locations/{loc['id']}", json={"name": "Kho A"}).json()["name"] == "Kho A"
    assert [x["code"] for x in officer.get("/api/storage-locations").json()] == ["KHO-A1", "KHO-CHUNG"]


def test_borrow_lifecycle(seed, login, db):
    admin, officer, loc, doc_id = _setup(seed, login)
    no_loc = _req(officer, doc_id, 1, 3)
    assert no_loc.status_code == 422
    assert no_loc.json()["error"]["code"] == "NO_PHYSICAL_COPY"
    r = officer.put(f"/api/documents/{doc_id}/storage-location", json={"storage_location_id": loc["id"]})
    assert r.json()["storage_location"]["code"] == "KHO-A1"
    assert _req(officer, doc_id, 3, 1).status_code == 422

    req = _req(officer, doc_id, 1, 5).json()
    assert req["status"] == "pending"
    assert req["storage_location"] == "KHO-A1 - Kho A - Kệ 1"
    approver = login("approver", features=F)
    created = approver.get("/api/notifications").json()["items"][0]
    assert created["type"] == "borrow.created"
    assert created["link_url"] == "/borrow-requests"
    assert officer.post(f"/api/borrow-requests/{req['id']}/approve").status_code == 403
    assert approver.post(f"/api/borrow-requests/{req['id']}/return").status_code == 409
    ok = approver.post(f"/api/borrow-requests/{req['id']}/approve").json()
    assert ok["status"] == "approved"
    assert ok["approver_name"] == "Approver"

    overlap = _req(officer, doc_id, 4, 8)
    assert overlap.status_code == 409
    assert overlap.json()["error"]["code"] == "BORROW_OVERLAP"
    other = _req(officer, doc_id, 6, 8).json()
    no_reason = approver.post(f"/api/borrow-requests/{other['id']}/reject", json={"reason": "  "})
    assert no_reason.status_code == 422  # v0.22: từ chối bắt buộc lý do
    assert approver.post(f"/api/borrow-requests/{other['id']}/reject").status_code == 422
    rejected = approver.post(f"/api/borrow-requests/{other['id']}/reject", json={"reason": "Hồ sơ đang kiểm kê"}).json()
    assert rejected["status"] == "rejected"
    assert rejected["reject_reason"] == "Hồ sơ đang kiểm kê"
    assert approver.post(f"/api/borrow-requests/{req['id']}/return").json()["status"] == "returned"
    mine = officer.get("/api/borrow-requests").json()
    assert mine["total"] == 2
    assert approver.get("/api/borrow-requests", params={"status": "returned"}).json()["total"] == 1
    types = [n["type"] for n in officer.get("/api/notifications").json()["items"]]
    assert {"borrow.approve", "borrow.reject", "borrow.return"} <= set(types)
    db.rollback()
    actions = set(db.scalars(select(AuditLog.action).where(AuditLog.module == "borrowing")).all())
    assert {
        "create_borrow_request",
        "borrow_approve",
        "borrow_reject",
        "borrow_return",
        "set_storage_location",
    } <= actions


def test_overdue_computed_and_reminded(seed, login, db):
    admin, officer, loc, doc_id = _setup(seed, login)
    officer.put(f"/api/documents/{doc_id}/storage-location", json={"storage_location_id": loc["id"]})
    req = _req(officer, doc_id, 0, 2).json()
    login("approver", features=F).post(f"/api/borrow-requests/{req['id']}/approve")
    row = db.get(BorrowRequest, UUID(req["id"]))
    row.from_date, row.to_date = D - timedelta(days=10), D - timedelta(days=1)
    db.commit()
    listed = officer.get("/api/borrow-requests", params={"overdue": True}).json()
    assert listed["total"] == 1
    assert listed["items"][0]["is_overdue"] is True
    assert remind_overdue() == 1
    assert officer.get("/api/notifications").json()["items"][0]["type"] == "borrow.overdue"
    assert admin.get("/api/dashboard").json()["extras"]["borrow_overdue"] == 1


def test_flag_off(seed, login):
    c = login("admin", features="")
    assert c.get("/api/borrow-requests").status_code == 404
    assert c.get("/api/storage-locations").status_code == 404


# ------------------------------------------------------------------ D-12 (SDD v0.13)
FW = "workflow,borrowing,notifications"


def _wf(seed, login):
    admin = login("admin", features=FW)
    loc = admin.post("/api/storage-locations", json={"name": "Kho B", "code": "kho-b"}).json()
    owner, approver = login("officer", features=FW), login("approver", features=FW)
    doc = upload(owner, seed["category"].id, make_pdf(["Ho so"]), "hs.pdf", title="Hồ sơ D12").json()["document_id"]
    return admin, owner, approver, loc, doc


def _publish(approver, doc):
    assert approver.post(f"/api/documents/{doc}/approval/approve").status_code == 200
    assert approver.post(f"/api/documents/{doc}/approval/publish").status_code == 200


def test_submit_requires_physical_copy_declaration(seed, login):
    admin, owner, approver, loc, doc = _wf(seed, login)
    base = f"/api/documents/{doc}/approval/submit"
    r = owner.post(base, json=VALID)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "PHYSICAL_COPY_REQUIRED"
    assert owner.post(base, json={**VALID, "has_physical_copy": True}).status_code == 422  # thiếu kho/kệ
    general = next(x for x in admin.get("/api/storage-locations").json() if x["is_virtual"])
    assert (
        owner.post(base, json={**VALID, "has_physical_copy": True, "storage_location_id": general["id"]}).status_code
        == 422
    )
    r = owner.post(base, json={**VALID, "has_physical_copy": True, "storage_location_id": loc["id"]})
    assert r.status_code == 200
    assert r.json()["approval_status"] == "pending_review"
    got = owner.get(f"/api/documents/{doc}/storage-location").json()
    assert got["has_physical_copy"] is True
    assert got["storage_location"]["code"] == "KHO-B"


def test_no_physical_copy_goes_to_general_store_and_cannot_be_borrowed(seed, login):
    admin, owner, approver, loc, doc = _wf(seed, login)
    owner.post(f"/api/documents/{doc}/approval/submit", json={**VALID, "has_physical_copy": False})
    got = owner.get(f"/api/documents/{doc}/storage-location").json()
    assert got["has_physical_copy"] is False
    assert got["storage_location"]["is_virtual"] is True
    _publish(approver, doc)
    r = _req(owner, doc, 1, 3)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "NO_PHYSICAL_COPY"
    general_id = got["storage_location"]["id"]
    assert admin.patch(f"/api/storage-locations/{general_id}", json={"name": "X"}).status_code == 409


def test_draft_cannot_be_borrowed_and_location_editable_after_publish(seed, login):
    admin, owner, approver, loc, doc = _wf(seed, login)
    owner.put(f"/api/documents/{doc}/storage-location", json={"storage_location_id": loc["id"]})
    r = _req(owner, doc, 1, 3)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "DOCUMENT_NOT_PUBLISHED"
    assert owner.post(f"/api/documents/{doc}/approval/submit", json=VALID).status_code == 200  # đã khai báo trước đó
    _publish(approver, doc)
    assert _req(owner, doc, 1, 3).status_code == 201
    other = admin.post("/api/storage-locations", json={"name": "Kho C", "code": "kho-c"}).json()
    body = {"has_physical_copy": True, "storage_location_id": other["id"]}
    # v0.22: sau xuất bản chỉ Kiểm duyệt viên phòng ban và Admin sửa vị trí; chủ sở hữu không
    assert owner.put(f"/api/documents/{doc}/storage-location", json=body).status_code == 403
    for who in (approver, admin):
        assert who.put(f"/api/documents/{doc}/storage-location", json=body).status_code == 200
    assert login("officerb", features=FW).put(f"/api/documents/{doc}/storage-location", json=body).status_code in (
        403,
        404,
    )


def _borrowed_and_waiting(seed, login):
    admin, officer, loc, doc_id = _setup(seed, login)
    officer.put(f"/api/documents/{doc_id}/storage-location", json={"storage_location_id": loc["id"]})
    approver = login("approver", features=F)
    borrowed = _req(officer, doc_id, 1, 2).json()
    assert approver.post(f"/api/borrow-requests/{borrowed['id']}/approve").status_code == 200
    waiting = _req(officer, doc_id, 5, 6).json()
    assert waiting["status"] == "pending"
    return officer, approver, doc_id, borrowed, waiting


def test_delete_document_with_borrows_requires_confirmation(seed, login, db):
    """v0.17: hồ sơ đang được mượn / có yêu cầu mượn -> người xóa phải xác nhận; xác nhận thì ghi nhận "Đã trả"
    cho lượt đang mượn, từ chối yêu cầu đang chờ, rồi mới xóa."""
    officer, approver, doc_id, borrowed, waiting = _borrowed_and_waiting(seed, login)
    name = seed["officer"].full_name

    r = officer.delete(f"/api/documents/{doc_id}")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "DOCUMENT_HAS_BORROWS"
    msg = r.json()["error"]["message"]
    assert f'Hồ sơ bản cứng đang được {name} mượn, bạn có muốn cập nhật trạng thái thành "Đã trả"' in msg
    assert "bạn có chắc chắn muốn từ chối yêu cầu mượn và xóa tài liệu?" in msg
    assert r.json()["error"]["details"] == {"borrowed_by": [name], "active_loans": 1, "pending_requests": 1}
    assert officer.get(f"/api/documents/{doc_id}").json()["lifecycle_status"] == "active"  # chưa xóa

    assert officer.delete(f"/api/documents/{doc_id}", params={"confirm_borrows": "true"}).status_code == 204
    db.rollback()
    assert db.get(BorrowRequest, UUID(borrowed["id"])).status == "returned"
    assert db.get(BorrowRequest, UUID(waiting["id"])).status == "rejected"
    actions = {log.action for log in db.scalars(select(AuditLog).where(AuditLog.module == "borrowing"))}
    assert {"borrow_return", "borrow_reject"} <= actions
    assert officer.get(f"/api/documents/{doc_id}").status_code == 404  # đã vào thùng rác


def test_delete_document_with_only_pending_request(seed, login, db):
    admin, officer, loc, doc_id = _setup(seed, login)
    officer.put(f"/api/documents/{doc_id}/storage-location", json={"storage_location_id": loc["id"]})
    waiting = _req(officer, doc_id, 1, 2).json()
    r = officer.delete(f"/api/documents/{doc_id}")
    assert r.status_code == 409
    assert r.json()["error"]["message"] == (
        "Tài liệu đang có 1 yêu cầu mượn, bạn có chắc chắn muốn từ chối yêu cầu mượn và xóa tài liệu?"
    )
    assert officer.delete(f"/api/documents/{doc_id}", params={"confirm_borrows": "true"}).status_code == 204
    db.rollback()
    assert db.get(BorrowRequest, UUID(waiting["id"])).status == "rejected"
    note = officer.get("/api/notifications").json()["items"]
    assert all(n["type"] != "borrow.reject" for n in note)  # người xóa cũng là người mượn: không tự báo cho mình


def test_delete_document_without_borrows_needs_no_confirmation(seed, login):
    _, officer, _, doc_id = _setup(seed, login)
    assert officer.delete(f"/api/documents/{doc_id}").status_code == 204


def test_borrower_notified_when_other_user_confirms_delete(seed, login, db):
    admin, officer, loc, doc_id = _setup(seed, login)
    officer.put(f"/api/documents/{doc_id}/storage-location", json={"storage_location_id": loc["id"]})
    approver = login("approver", features=F)
    borrowed = _req(officer, doc_id, 1, 2).json()
    approver.post(f"/api/borrow-requests/{borrowed['id']}/approve")
    assert admin.delete(f"/api/documents/{doc_id}", params={"confirm_borrows": "true"}).status_code == 204
    note = officer.get("/api/notifications").json()["items"][0]
    assert note["title"] == "Đã ghi nhận trả hồ sơ"
    assert note["type"] == "borrow.return"
