"""Hồi quy các lỗi kiểm thử hộp đen v0.25.2 (document/TC_FAIL.xlsx) - phần máy chủ."""

from datetime import date, timedelta

from tests.conftest import VALID, make_pdf, make_png, run_all_jobs, upload

D = date.today()


# ---------------------------------------------------------------- BUG-15: không lưu dữ liệu nội bộ ở trình duyệt
def test_api_responses_not_cached(seed, login):
    c = login("admin")
    assert c.get("/api/auth/me").headers["cache-control"] == "no-store"
    assert c.get("/api/documents").headers["cache-control"] == "no-store"


# ---------------------------------------------------------------- BUG-06, BUG-07, BUG-11: phòng ban
def test_department_validation(seed, login):
    c = login("admin")
    spaces = c.post("/api/departments", json={"code": "KT2", "name": "   "})
    assert spaces.status_code == 422
    assert spaces.json()["error"]["fields"] == {"name": "required"}
    special = c.post("/api/departments", json={"code": "TEST @<b>!", "name": "Phòng thử"})
    assert special.status_code == 422
    assert special.json()["error"]["fields"] == {"code": "invalid"}
    dup = c.post("/api/departments", json={"code": "A2", "name": "  phòng   a "})
    assert dup.status_code == 409
    assert dup.json()["error"]["fields"] == {"name": "duplicate"}
    ok = c.post("/api/departments", json={"code": "tn_01", "name": "Phòng Thử nghiệm"})
    assert ok.status_code == 201
    assert ok.json()["code"] == "TN_01"
    rename = c.patch(f"/api/departments/{ok.json()['id']}", json={"name": "Phòng B"})
    assert rename.status_code == 409
    assert c.patch(f"/api/departments/{ok.json()['id']}", json={"name": "Phòng Thử nghiệm"}).status_code == 200


# ---------------------------------------------------------------- BUG-05: điện thoại
def test_phone_must_be_digits(seed, login):
    c = login("officer")
    bad = c.patch("/api/account", json={"phone": "09abc"})
    assert bad.status_code == 422
    assert bad.json()["error"]["fields"] == {"phone": "invalid"}
    assert c.patch("/api/account", json={"phone": "123"}).status_code == 422
    assert c.patch("/api/account", json={"phone": "+84 912 345 678"}).json()["phone"] == "+84 912 345 678"
    assert c.patch("/api/account", json={"phone": ""}).json()["phone"] is None


# ---------------------------------------------------------------- BUG-24, BUG-40: tìm theo tên không dấu
def test_name_search_ignores_accents(seed, login):
    c = login("officer")
    upload(c, seed["category"].id, make_pdf(["a"]), "a.pdf", title="Hợp đồng thuê kho")
    upload(c, seed["category"].id, make_pdf(["b"]), "b.pdf", title="Công văn số 5")
    for q in ("hop dong", "HỢP ĐỒNG", "Hợp đồng", "thue kho"):
        items = c.get("/api/documents", params={"q": q}).json()["items"]
        assert [d["title"] for d in items] == ["Hợp đồng thuê kho"], q
    admin = login("admin")
    admin.patch(f"/api/users/{seed['officer'].id}", json={"full_name": "Kế Toán 1"})
    users = admin.get("/api/users", params={"q": "ke toan"}).json()["items"]
    assert [u["full_name"] for u in users] == ["Kế Toán 1"]


# ---------------------------------------------------------------- BUG-30, BUG-36, BUG-37, BUG-38
def test_document_code_validation(seed, login):
    c = login("officer")
    doc = upload(c, seed["category"].id, make_pdf(["a"]), "a.pdf").json()["document_id"]
    bad = c.patch(f"/api/documents/{doc}", json={"document_code": "@#$%^&*()"})
    assert bad.status_code == 422
    assert bad.json()["error"]["fields"] == {"document_code": "invalid"}
    ok = c.patch(f"/api/documents/{doc}", json={"document_code": " 15/2026/QĐ-UBND "})
    assert ok.json()["document_code"] == "15/2026/QĐ-UBND"


def test_extracted_fields_date_sync_and_updated_at(seed, login, fake_engine, enqueued):
    c = login("officer", features="extraction")
    doc = upload(c, seed["category2"].id, make_png(), "cv.png").json()["document_id"]
    run_all_jobs(enqueued)
    before = c.get(f"/api/documents/{doc}").json()["updated_at"]
    base = f"/api/documents/{doc}/fields"
    bad = c.put(f"{base}/ngay_ban_hanh", json={"field_value": "31/02/2026", "is_verified": True})
    assert bad.status_code == 422
    ok = c.put(f"{base}/ngay_ban_hanh", json={"field_value": "05/03/2026", "is_verified": True})
    assert ok.json()["field_value"] == "2026-03-05"
    after = c.get(f"/api/documents/{doc}").json()["updated_at"]
    assert after > before  # BUG-38
    c.put(f"{base}/so_hieu", json={"field_value": "15/TEST-2026", "is_verified": True})
    assert c.get(f"/api/documents/{doc}").json()["document_code"] == "15/TEST-2026"  # BUG-37


# ---------------------------------------------------------------- BUG-26: nhật ký giữ tên tại thời điểm ghi
def test_audit_keeps_title_at_time(seed, login):
    c = login("officer")
    doc = upload(c, seed["category"].id, make_pdf(["a"]), "a.pdf", title="TEST_nhap2").json()["document_id"]
    c.patch(f"/api/documents/{doc}", json={"title": "TEST_ten_moi"})
    logs = login("admin").get("/api/audit", params={"document_id": doc}).json()["items"]
    titles = {x["action"]: x["document_title"] for x in logs}
    assert titles["upload_document"] == "TEST_nhap2"
    assert titles["update_document"] == "TEST_ten_moi"


# ---------------------------------------------------------------- BUG-08, BUG-09, BUG-20, BUG-21: mượn hồ sơ
FW = "workflow,borrowing,notifications"


def _published(seed, login, db, department: bool = True):
    admin = login("admin", features=FW)
    loc = admin.post("/api/storage-locations", json={"name": "Kho T", "code": "kho-t"}).json()
    owner, approver = login("officer", features=FW), login("approver", features=FW)
    doc = upload(owner, seed["category"].id, make_pdf(["Ho so"]), "hs.pdf", title="TEST_Hợp đồng số 1")
    doc_id = doc.json()["document_id"]
    owner.post(
        f"/api/documents/{doc_id}/approval/submit",
        json={**VALID, "has_physical_copy": True, "storage_location_id": loc["id"]},
    )
    approver.post(f"/api/documents/{doc_id}/approval/approve")
    approver.post(f"/api/documents/{doc_id}/approval/publish")
    if not department:
        from uuid import UUID

        from app.modules.documents.infrastructure.models import Document

        db.get(Document, UUID(doc_id)).department_id = None
        db.commit()
    return admin, owner, approver, doc_id


def _borrow(client, doc_id, start, end):
    return client.post(
        "/api/borrow-requests",
        json={
            "document_id": doc_id,
            "from_date": str(D + timedelta(days=start)),
            "to_date": str(D + timedelta(days=end)),
        },
    )


def test_borrow_limits(seed, login, db):
    admin, owner, approver, doc = _published(seed, login, db)
    too_long = _borrow(owner, doc, 0, 365 * 73)
    assert too_long.status_code == 422
    assert too_long.json()["error"]["fields"] == {"to_date": "range_too_long"}
    first = _borrow(owner, doc, 1, 5)
    assert first.status_code == 201
    dup = _borrow(owner, doc, 3, 7)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "BORROW_PENDING_EXISTS"
    assert _borrow(owner, doc, 10, 12).status_code == 201  # không trùng thời gian thì được
    # BUG-21: hủy xuất bản sau khi tạo yêu cầu -> không duyệt được
    approver.post(f"/api/documents/{doc}/approval/unpublish", json={"comments": "Sai sót cần sửa"})
    r = approver.post(f"/api/borrow-requests/{first.json()['id']}/approve")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "DOCUMENT_NOT_PUBLISHED"


def test_borrow_notification_only_to_reviewers_in_scope(seed, login, db):
    admin, owner, approver, doc = _published(seed, login, db, department=False)
    before = len(approver.get("/api/notifications").json()["items"])
    assert _borrow(admin, doc, 1, 3).status_code == 201
    after = approver.get("/api/notifications").json()["items"]
    assert len(after) == before  # BUG-20: Kiểm duyệt viên không xem được tài liệu này thì không nhận thông báo


# ---------------------------------------------------------------- BUG-42, BUG-43: gửi duyệt
def test_submit_warnings_and_owner_must_withdraw(seed, login, fake_engine, enqueued):
    admin = login("admin", features="workflow")
    doc = upload(admin, seed["category"].id, make_png(), "a.png", title="TEST_trong").json()["document_id"]
    run_all_jobs(enqueued)
    page = admin.get(f"/api/documents/{doc}/pages/1").json()
    saved = admin.put(
        f"/api/documents/{doc}/pages/1/correction",
        json={"corrected_text": "", "base_version": page["version"]},
    )
    assert saved.status_code in (200, 201), saved.text
    state = admin.get(f"/api/documents/{doc}/approval").json()
    assert state["empty_text_pages"] == [1]
    assert admin.post(f"/api/documents/{doc}/approval/submit", json=VALID).status_code == 200
    # Admin tự gửi duyệt tài liệu của mình: phải Rút lại mới sửa được
    r = admin.patch(f"/api/documents/{doc}", json={"title": "TEST_sua khi cho duyet"})
    assert r.status_code == 403
    assert "Rút lại" in r.json()["error"]["message"]
