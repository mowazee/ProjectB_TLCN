"""v0.23 (Fix_V2): cảnh báo tài liệu trùng (mục 1), lý do từ chối duyệt (mục 3), mốc thời gian phiếu mượn (mục 4),
chặn năm không hợp lệ khi lọc ngày (mục 7)."""

import hashlib
import uuid
from datetime import date, timedelta

from app.modules.documents.application.duplicates import backfill_file_hashes
from app.modules.documents.infrastructure.models import Document
from tests.conftest import VALID, make_pdf, upload

F = "workflow,notifications"


def _dup(c, **body):
    r = c.post("/api/documents/duplicates", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_upload_stores_hash_and_duplicates_are_scoped(seed, login, db):
    officer = login("officer")
    data = make_pdf(["Hợp đồng ABC"])
    doc_id = upload(officer, seed["category"].id, data, "a.pdf", title="Hợp đồng  ABC").json()["document_id"]
    sha = hashlib.sha256(data).hexdigest()
    assert db.get(Document, uuid.UUID(doc_id)).file_sha256 == sha

    by_file = _dup(officer, sha256=sha.upper(), title="Tiêu đề khác")
    assert [(d["id"], d["matches"]) for d in by_file] == [(doc_id, ["file"])]
    by_title = _dup(officer, title="  hợp đồng abc ")  # gộp khoảng trắng, không phân biệt hoa thường
    assert [(d["id"], d["matches"]) for d in by_title] == [(doc_id, ["title"])]
    both = _dup(officer, sha256=sha, title="Hợp đồng ABC")
    assert both[0]["matches"] == ["file", "title"]
    assert _dup(officer, title="Không trùng") == []
    assert _dup(officer) == []
    assert officer.post("/api/documents/duplicates", json={"sha256": "xyz"}).status_code == 422

    # Phòng ban khác không thấy tài liệu nội bộ phòng A -> không lộ qua cảnh báo trùng
    assert _dup(login("officerb"), sha256=sha, title="Hợp đồng ABC") == []

    # Tài liệu trong thùng rác không tính là trùng
    assert officer.delete(f"/api/documents/{doc_id}").status_code == 204
    assert _dup(officer, sha256=sha) == []


def test_backfill_hashes_old_documents(seed, login, db):

    officer = login("officer")
    data = make_pdf(["Tài liệu cũ"])
    doc_id = uuid.UUID(upload(officer, seed["category"].id, data, "old.pdf").json()["document_id"])
    doc = db.get(Document, doc_id)
    doc.file_sha256 = None  # giả lập tài liệu tải lên trước migration 0123
    db.commit()

    assert backfill_file_hashes()["hashed"] >= 1
    db.expire_all()
    assert db.get(Document, doc_id).file_sha256 == hashlib.sha256(data).hexdigest()
    assert backfill_file_hashes() == {"hashed": 0, "missing": 0}  # idempotent


def test_rejected_document_shows_reason_mark(seed, login):
    officer = login("officer", features=F)
    approver = login("approver", features=F)
    doc_id = upload(officer, seed["category"].id, make_pdf(["Tu choi"]), "r.pdf", title="Từ chối").json()["document_id"]
    assert officer.post(f"/api/documents/{doc_id}/approval/submit", json=VALID).status_code == 200
    r = approver.post(f"/api/documents/{doc_id}/approval/reject", json={"comments": "Thiếu chữ ký"})
    assert r.status_code == 200

    got = officer.get(f"/api/documents/{doc_id}").json()
    assert got["approval_status"] == "rejected"
    assert got["marks"] == [{"code": "rejected_reason", "label": "Lý do từ chối", "note": "Thiếu chữ ký"}]
    # Lọc "Trả lại – Hủy xuất bản" không lẫn tài liệu bị từ chối
    assert officer.get("/api/documents", params={"mark": "returned_unpublished"}).json()["total"] == 0

    assert officer.post(f"/api/documents/{doc_id}/approval/submit", json=VALID).status_code == 200
    assert officer.get(f"/api/documents/{doc_id}").json()["marks"] == []


def test_borrow_timeline_fields(seed, login):
    fb = "borrowing,notifications"
    admin = login("admin", features=fb)
    loc = admin.post("/api/storage-locations", json={"name": "Kho A", "code": "kho-a"}).json()
    officer = login("officer", features=fb)
    approver = login("approver", features=fb)
    doc_id = upload(officer, seed["category"].id, make_pdf(["Ho so"]), "hs.pdf").json()["document_id"]
    officer.put(f"/api/documents/{doc_id}/storage-location", json={"storage_location_id": loc["id"]})

    def req(start, end):
        d = date.today()
        body = {"document_id": doc_id, "from_date": str(d + timedelta(start)), "to_date": str(d + timedelta(end))}
        return officer.post("/api/borrow-requests", json=body).json()

    a = req(1, 2)
    assert a["decided_at"] is None
    assert a["returned_at"] is None
    assert a["returned_by_name"] is None
    ok = approver.post(f"/api/borrow-requests/{a['id']}/approve").json()
    assert ok["approver_name"] == "Approver"
    assert ok["decided_at"]
    assert ok["returned_at"] is None
    back = approver.post(f"/api/borrow-requests/{a['id']}/return").json()
    assert back["returned_at"]
    assert back["returned_by_name"] == "Approver"
    assert back["decided_at"] == ok["decided_at"]  # trả hồ sơ không ghi đè lúc duyệt

    b = req(3, 4)
    rej = approver.post(f"/api/borrow-requests/{b['id']}/reject", json={"reason": "Đang kiểm kê"}).json()
    assert rej["decided_at"]
    assert rej["returned_at"] is None


def test_date_filter_rejects_out_of_range_year(seed, login):
    officer = login("officer")
    r = officer.get("/api/documents", params={"date_from": "0026-02-19", "date_to": "2026-12-17"})
    assert r.status_code == 422
    assert officer.get("/api/documents", params={"date_to": "2101-01-01"}).status_code == 422
    assert officer.get("/api/documents", params={"date_from": "2000-01-01"}).status_code == 200


def test_bulk_import_report_flags_duplicates(seed, login, enqueued):
    import io
    import zipfile

    from app.modules.jobs.application.runner import run_job

    officer = login("officer", features="imports")
    data = make_pdf(["Hợp đồng trùng"])
    existing = upload(officer, seed["category"].id, data, "goc.pdf", title="Bản gốc").json()["document_id"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("trung.pdf", data)
        zf.writestr("moi.pdf", make_pdf(["Khác hẳn"]))
        zf.writestr("manifest.csv", "file_name,title\ntrung.pdf,Bản sao\nmoi.pdf,Tài liệu mới\n")
    r = officer.post(
        "/api/imports",
        data={"category_id": str(seed["category"].id)},
        files=[("files", ("lo.zip", buf.getvalue(), "application/zip"))],
    )
    assert r.status_code == 202, r.text
    job_id = uuid.UUID(r.json()["job_id"])
    assert run_job(job_id).value == "completed"

    by = {f["name"]: f for f in officer.get(f"/api/imports/{job_id}").json()["files"]}
    assert by["lo.zip/trung.pdf"]["status"] == "imported"  # chỉ cảnh báo, vẫn nhập
    assert by["lo.zip/trung.pdf"]["duplicates"] == [{"id": existing, "title": "Bản gốc", "matches": ["file"]}]
    assert by["lo.zip/moi.pdf"]["duplicates"] == []


def test_titles_are_whitespace_normalized_on_create_and_update(seed, login):
    officer = login("officer")
    doc_id = upload(
        officer, seed["category"].id, make_pdf(["x"]), "a.pdf", title="  Thư cảm   ơn \t số\u00a01  "
    ).json()["document_id"]
    assert officer.get(f"/api/documents/{doc_id}").json()["title"] == "Thư cảm ơn số 1"
    no_title = upload(officer, seed["category"].id, make_pdf(["y"]), "Báo  cáo   quý.pdf").json()["document_id"]
    assert officer.get(f"/api/documents/{no_title}").json()["title"] == "Báo cáo quý"

    r = officer.patch(f"/api/documents/{doc_id}", json={"title": " Thư  cảm    ơn  "})
    assert r.status_code == 200
    assert r.json()["title"] == "Thư cảm ơn"
    blank = officer.patch(f"/api/documents/{doc_id}", json={"title": "    "})
    assert blank.status_code == 422
    assert officer.get(f"/api/documents/{doc_id}").json()["title"] == "Thư cảm ơn"


def test_local_time_text_uses_app_timezone():
    from datetime import UTC, datetime

    from app.shared.db import local_time_text

    # 13:38 UTC = 20:38 giờ Việt Nam; SQLite trả datetime không tzinfo (hiểu là UTC)
    assert local_time_text(datetime(2026, 12, 20, 13, 38, tzinfo=UTC)) == "20:38 20/12/2026"
    assert local_time_text(datetime(2026, 12, 20, 17, 5)) == "00:05 21/12/2026"
