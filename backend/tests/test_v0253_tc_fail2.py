"""Hồi quy các lỗi kiểm thử hộp đen v0.25.2, đợt 2 (document/TC_FAIL2.xlsx) - phần máy chủ."""

from datetime import date, timedelta

from tests.conftest import VALID, make_pdf, upload

D = date.today()
FW = "workflow,borrowing,notifications"
CHECKS = ["validity", "physical_copy", "extraction", "metadata"]


def _published(seed, login):
    admin = login("admin", features=FW)
    b1 = admin.post("/api/storage-locations", json={"name": "Kệ B1", "code": "kho-b1"}).json()
    general = next(x for x in admin.get("/api/storage-locations").json() if x["is_virtual"])
    owner, approver = login("officer", features=FW), login("approver", features=FW)
    doc_id = upload(owner, seed["category"].id, make_pdf(["Ho so"]), "hs.pdf", title="TEST_Hợp đồng số 1").json()[
        "document_id"
    ]
    owner.post(
        f"/api/documents/{doc_id}/approval/submit",
        json={**VALID, "has_physical_copy": True, "storage_location_id": b1["id"]},
    )
    approver.post(f"/api/documents/{doc_id}/approval/approve")
    approver.post(f"/api/documents/{doc_id}/approval/publish")
    return admin, owner, approver, doc_id, b1, general


def _borrow(client, doc_id, start, end, purpose=None):
    return client.post(
        "/api/borrow-requests",
        json={
            "document_id": doc_id,
            "from_date": str(D + timedelta(days=start)),
            "to_date": str(D + timedelta(days=end)),
            "purpose": purpose,
        },
    )


# ---------------------------------------------------------------- BUG-46, BUG-48, BUG-49, BUG-51, BUG-59
def test_borrow_location_rules(seed, login):
    admin, owner, approver, doc, b1, general = _published(seed, login)
    loc_url = f"/api/documents/{doc}/storage-location"
    req = _borrow(owner, doc, 1, 3).json()
    assert approver.get(loc_url).json()["pending_requests"] == 1
    # BUG-46: còn yêu cầu chờ duyệt -> không chuyển sang Kho chung
    r = approver.put(loc_url, json={"storage_location_id": general["id"]})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "BORROW_PENDING_EXISTS"
    # BUG-59: lý do từ chối tối thiểu 5 ký tự
    short = approver.post(f"/api/borrow-requests/{req['id']}/reject", json={"reason": "a"})
    assert short.status_code == 422
    assert short.json()["error"]["fields"] == {"reason": "too_short"}
    approved = approver.post(f"/api/borrow-requests/{req['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["storage_location"] == "KHO-B1 - Kệ B1"
    # BUG-48: đang mượn -> không đổi vị trí
    assert approver.get(loc_url).json()["active_loans"] == 1
    on_loan = approver.put(loc_url, json={"storage_location_id": general["id"]})
    assert on_loan.status_code == 409
    assert on_loan.json()["error"]["code"] == "DOCUMENT_ON_LOAN"
    assert approver.post(f"/api/borrow-requests/{req['id']}/return").status_code == 200
    assert approver.put(loc_url, json={"storage_location_id": general["id"]}).status_code == 200
    # BUG-49: lượt cũ giữ vị trí lúc mượn
    rows = approver.get("/api/borrow-requests", params={"document_id": doc}).json()["items"]
    assert rows[0]["storage_location"] == "KHO-B1 - Kệ B1"


def test_approve_rejected_when_no_physical_copy(seed, login, db):
    admin, owner, approver, doc, b1, general = _published(seed, login)
    req = _borrow(owner, doc, 1, 3).json()
    # vị trí bị đổi trực tiếp trong CSDL (dữ liệu cũ, trước khi có kiểm tra khi đổi kho)
    from sqlalchemy import update

    from app.modules.borrowing.infrastructure.models import documents_location

    db.execute(update(documents_location).values(storage_location_id=general["id"], has_physical_copy=False))
    db.commit()
    r = approver.post(f"/api/borrow-requests/{req['id']}/approve")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "NO_PHYSICAL_COPY"


def test_borrow_purpose_limit(seed, login):
    admin, owner, approver, doc, b1, general = _published(seed, login)
    assert _borrow(owner, doc, 1, 2, purpose="W" * 501).status_code == 422
    assert _borrow(owner, doc, 1, 2, purpose="W" * 500).status_code == 201


# ---------------------------------------------------------------- BUG-47: xuất bản lại sau khi sửa
def test_republish_after_edit_needs_checks(seed, login):
    admin, owner, approver, doc, b1, general = _published(seed, login)
    approver.post(f"/api/documents/{doc}/approval/unpublish", json={"comments": "Cần sửa tiêu đề"})
    assert approver.get(f"/api/documents/{doc}/approval").json()["edited_since_unpublish"] is False
    assert admin.patch(f"/api/documents/{doc}", json={"title": "TEST_Hop dong da sua noi dung"}).status_code == 200
    assert admin.get(f"/api/documents/{doc}/approval").json()["edited_since_unpublish"] is True
    r = admin.post(f"/api/documents/{doc}/approval/publish")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "CHECKLIST_REQUIRED"
    ok = admin.post(f"/api/documents/{doc}/approval/publish", json={"confirmed_checks": CHECKS})
    assert ok.status_code == 200
    history = admin.get(f"/api/documents/{doc}/approvals").json()
    assert history[-1]["action"] == "publish"
    assert history[-1]["comments"].startswith("Xuất bản lại sau khi sửa nội dung")


def test_republish_without_edit_unchanged(seed, login):
    admin, owner, approver, doc, b1, general = _published(seed, login)
    approver.post(f"/api/documents/{doc}/approval/unpublish", json={"comments": "Tạm ẩn"})
    assert approver.post(f"/api/documents/{doc}/approval/publish").status_code == 200


# ---------------------------------------------------------------- BUG-54, BUG-55: tìm kiếm
def test_search_word_order_and_code(seed, login):
    c = login("officer")
    a = upload(c, seed["category"].id, make_pdf(["x"]), "a.pdf", title="HỢP ĐỒNG THUÊ VĂN PHÒNG 0315.2026")
    upload(c, seed["category"].id, make_pdf(["y"]), "b.pdf", title="Thuê hợp đồng mẫu")
    hits = c.get("/api/search", params={"q": "thuê hợp đồng"}).json()["items"]
    titles = [h["title"] for h in hits]
    assert "HỢP ĐỒNG THUÊ VĂN PHÒNG 0315.2026" in titles
    assert titles[0] == "Thuê hợp đồng mẫu"  # cụm khớp nguyên văn xếp trước
    doc = a.json()["document_id"]
    c.patch(f"/api/documents/{doc}", json={"document_code": "15/TEST-2026"})
    by_code = c.get("/api/search", params={"q": "15/TEST-2026"}).json()["items"]
    assert [h["document_id"] for h in by_code] == [doc]
    assert by_code[0]["code_match"] is True


# ---------------------------------------------------------------- BUG-56, BUG-57, BUG-58: so khớp không dấu
def test_lookup_audit_guides_ignore_accents(seed, login, db):
    admin = login("admin", features="guides")
    admin.patch(f"/api/users/{seed['officer'].id}", json={"full_name": "Kế Toán 1"})
    assert [u["full_name"] for u in admin.get("/api/users/lookup", params={"q": "ke toan"}).json()] == ["Kế Toán 1"]
    officer = login("officer")
    upload(officer, seed["category"].id, make_pdf(["a"]), "a.pdf")
    logs = admin.get("/api/audit", params={"user": "ke toan"}).json()["items"]
    assert logs
    assert {x["user_name"] for x in logs} == {"Kế Toán 1"}
    from app.modules.guides.infrastructure.models import GuideDocument

    db.add(
        GuideDocument(
            title="HƯỚNG DẪN SỬ DỤNG HỆ THỐNG",
            file_name="hd.pdf",
            storage_key="g/hd.pdf",
            mime_type="application/pdf",
            bytes=1,
        )
    )
    db.commit()
    guides = admin.get("/api/guides", params={"q": "huong dan"}).json()["items"]
    assert [g["title"] for g in guides] == ["HƯỚNG DẪN SỬ DỤNG HỆ THỐNG"]


# ---------------------------------------------------------------- BUG-60: tài liệu đi kèm trùng
def test_duplicate_attachment_rejected(seed, login):
    c = login("officer")
    doc = upload(c, seed["category"].id, make_pdf(["a"]), "a.pdf").json()["document_id"]
    base = f"/api/documents/{doc}/attachments"
    assert c.post(base, files=[("files", ("TEST_vanban.txt", b"noi dung", "text/plain"))]).status_code == 201
    dup = c.post(base, files=[("files", ("TEST_vanban.txt", b"noi dung", "text/plain"))])
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "ATTACHMENT_DUPLICATE"
    renamed = c.post(base, files=[("files", ("ban-sao.txt", b"noi dung", "text/plain"))])
    assert renamed.status_code == 409  # trùng nội dung dù khác tên
    assert len(c.get(base).json()) == 1


# ---------------------------------------------------------------- BUG-64: lỗi dữ liệu nhập
def test_import_data_error_message():
    from app.modules.jobs.domain.model import public_error_message

    msg = public_error_message("METADATA_INVALID", "manifest.csv thiếu cột file_name")
    assert msg is not None
    assert "Lỗi hệ thống" not in msg
    assert "thiếu cột file_name" in msg
    assert public_error_message("INTERNAL_ERROR", "Traceback ...") == "Lỗi hệ thống khi xử lý."
