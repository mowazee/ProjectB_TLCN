"""v0.21.3: lỗi phát hiện khi kiểm thử trên production.

1. Chỉ rút lại tài liệu khi Chờ duyệt (Đã duyệt / Đã xuất bản thì không).
2. Hàng đợi xử lý không hiện job đã kết thúc quá số ngày lưu (kể cả job mới nhất mà purge giữ lại).
3. Trang Duyệt tài liệu có tab Chờ xuất bản (status=approved) để xuất bản tiếp tài liệu đã duyệt.
4. Danh sách tài liệu, tìm kiếm, hàng chờ duyệt mặc định hiện cả tài liệu hết hiệu lực, khớp số liệu Tổng quan.
5. Lọc dòng "bịa chữ" của VietOCR trên dòng chấm trống.
"""

import uuid
from datetime import timedelta

from app.modules.documents.application import validity
from app.modules.documents.infrastructure.models import Document, DocumentPage
from app.modules.jobs.infrastructure.models import ProcessingJob
from app.modules.ocr.domain.charset import sanitize
from app.modules.ocr.domain.hallucination import find_hallucinated
from app.modules.ocr.domain.ports import OcrLine, OcrOutput, needs_review
from app.shared.db import utcnow
from tests.conftest import VALID, make_pdf, upload

F = "workflow,notifications"


def _set_db(db, doc_id, **values):
    db.rollback()
    d = db.get(Document, uuid.UUID(doc_id))
    for k, v in values.items():
        setattr(d, k, v)
    db.commit()


def _doc(c, seed, title):
    return upload(c, seed["category"].id, make_pdf([title]), "a.pdf", title=title).json()["document_id"]


def test_withdraw_only_while_pending(seed, login):
    officer = login("officer", features=F)
    approver = login("approver", features=F)
    doc_id = _doc(officer, seed, "Quyết định 1")
    act = lambda c, a: c.post(f"/api/documents/{doc_id}/approval/{a}", json=VALID if a == "submit" else {})  # noqa: E731
    assert act(officer, "submit").status_code == 200
    assert "withdraw" in officer.get(f"/api/documents/{doc_id}").json()["permissions"]
    assert act(approver, "approve").status_code == 200
    # Đã duyệt: không còn nút Rút lại, gọi thẳng API -> 409
    assert officer.get(f"/api/documents/{doc_id}/approval").json()["allowed_actions"] == []
    assert "withdraw" not in officer.get(f"/api/documents/{doc_id}").json()["permissions"]
    r = act(officer, "withdraw")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_TRANSITION"
    assert act(approver, "publish").status_code == 200
    assert act(officer, "withdraw").status_code == 409


def test_publish_queue_lists_approved_documents(seed, login):
    officer = login("officer", features=F)
    approver = login("approver", features=F)
    a, b = _doc(officer, seed, "Tài liệu A"), _doc(officer, seed, "Tài liệu B")
    for d in (a, b):
        assert officer.post(f"/api/documents/{d}/approval/submit", json=VALID).status_code == 200
    assert approver.post(f"/api/documents/{a}/approval/approve").status_code == 200

    pending = approver.get("/api/reviews").json()
    assert [i["document_id"] for i in pending["items"]] == [b]
    assert pending["items"][0]["approval_status"] == ("pending_review")
    approved = approver.get("/api/reviews", params={"status": "approved"}).json()
    assert approved["total"] == 1
    item = approved["items"][0]
    assert item["document_id"] == a
    assert item["approval_status"] == "approved"
    assert item["approved_by"] == "Approver"
    assert item["approved_at"]
    assert item["submitted_by"] == "Officer"
    assert approver.get("/api/reviews", params={"status": "draft"}).status_code == 422
    assert officer.get("/api/reviews", params={"status": "approved"}).status_code == 403

    extras = approver.get("/api/dashboard").json()["extras"]
    assert extras["documents_pending_review"] == 1
    assert extras["documents_pending_publish"] == 1
    assert "documents_pending_publish" not in officer.get("/api/dashboard").json()["extras"]

    # Xuất bản (lẻ hoặc hàng loạt) -> rời tab Chờ xuất bản
    checks = ["validity", "physical_copy", "extraction", "metadata"]
    r = approver.post("/api/reviews/bulk", json={"action": "publish", "document_ids": [a], "confirmed_checks": checks})
    assert r.json()["succeeded"] == 1
    assert approver.get("/api/reviews", params={"status": "approved"}).json()["total"] == 0


def test_dashboard_counts_expired_like_document_list(seed, login, db):
    """Tổng quan tính cả tài liệu hết hiệu lực; danh sách, hàng chờ duyệt mặc định cũng hiện nên số liệu khớp."""
    officer = login("officer", features=F)
    approver = login("approver", features=F)
    keep = _doc(officer, seed, "Còn hiệu lực")
    gone = _doc(officer, seed, "Hết hiệu lực")
    for d in (keep, gone):
        assert officer.post(f"/api/documents/{d}/approval/submit", json=VALID).status_code == 200
    _set_db(db, gone, validity_status="effective_until", valid_until=validity.today() - timedelta(days=1))

    assert officer.get("/api/documents").json()["total"] == 2 == officer.get("/api/dashboard").json()["documents"]
    assert approver.get("/api/reviews").json()["total"] == 2
    assert approver.get("/api/dashboard").json()["extras"]["documents_pending_review"] == 2
    assert officer.get("/api/documents", params={"include_expired": "false"}).json()["total"] == 1


def test_job_queue_hides_jobs_past_retention(seed, login, db):
    officer = login("officer")
    body = upload(officer, seed["category"].id, make_pdf(["a"]), "a.pdf").json()
    job_id = body["job_id"]
    assert job_id in {j["id"] for j in officer.get("/api/jobs").json()["items"]}
    db.rollback()
    job = db.get(ProcessingJob, uuid.UUID(job_id))
    job.status, job.finished_at = "completed", utcnow() - timedelta(days=40)  # quá 30 ngày mặc định
    db.commit()
    assert job_id not in {j["id"] for j in officer.get("/api/jobs").json()["items"]}
    # job vẫn còn để trang tài liệu hiện trạng thái OCR
    assert officer.get(f"/api/documents/{body['document_id']}").json()["job_id"] == job_id


def test_review_queue_reports_needs_review_pages(seed, login, db):
    """v0.21.3: hàng chờ trả số trang cần xem lại để giao diện cảnh báo trước khi duyệt/xuất bản."""
    officer = login("officer", features=F)
    approver = login("approver", features=F)
    doc_id = _doc(officer, seed, "Có trang cần xem lại")
    assert officer.post(f"/api/documents/{doc_id}/approval/submit", json=VALID).status_code == 200
    assert approver.get("/api/reviews").json()["items"][0]["needs_review_pages"] == 0
    db.rollback()
    for n in (1, 2):
        db.add(
            DocumentPage(
                document_id=uuid.UUID(doc_id),
                page_number=n,
                image_key=f"t/{n}.png",
                width=10,
                height=10,
                ocr_status="needs_review",
            )
        )
    db.commit()
    assert approver.get("/api/reviews").json()["items"][0]["needs_review_pages"] == 2
    assert officer.get(f"/api/documents/{doc_id}").json()["needs_review_pages"] == 2


def _line(text, score=0.9):
    return OcrLine(text, score, None)


def test_hallucinated_lines_dropped():
    texts = [
        "THẨM QUYỀN BAN HÀNH",
        "Căn cứ...",
        "QUYẾT NGHỊ:",
        "CONTRACTIONALIZED CONTRACTIONS",
        "6",
        "Contransitionalism CONTRANSITIONALISTS",
        "Contransition CONTRANSITIONALISTS CONTRANSITIONALISTS",
        "CONTRANSITIONALISTS",
        "CONTRANSITIONALISTS minian",
        "Nơi nhận",
    ]
    assert find_hallucinated([_line(t) for t in texts]) == {3, 5, 6, 7, 8}
    out = sanitize(OcrOutput(lines=[_line(t) for t in texts], engine="vietocr", engine_version="t"))
    assert out.text.splitlines() == ["THẨM QUYỀN BAN HÀNH", "Căn cứ...", "QUYẾT NGHỊ:", "6", "Nơi nhận"]
    assert out.flagged_chars > 0
    assert needs_review(out, 0.5)


def test_real_text_kept():
    texts = [
        "CÔNG TY TNHH INTERNATIONAL TECHNOLOGY",
        "INTERNATIONAL TECHNOLOGY CORPORATION",
        "Hợp đồng cung cấp và triển khai phần mềm",
        "Email: administrator@example.com, administration@example.com",  # email/URL không xét
        "Website: https://administration.example.com/administrator",
        "Quản lý CONTRACTIONALIZED CONTRACTIONS",  # dòng có chữ tiếng Việt có dấu: giữ
    ]
    assert find_hallucinated([_line(t) for t in texts]) == set()
