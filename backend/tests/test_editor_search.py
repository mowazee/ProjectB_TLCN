"""FR-05 (UC-03), FR-06 (UC-04, UC-05a), FR-08 dashboard (UC-07)."""

import uuid
from datetime import timedelta

from sqlalchemy import select

from app.modules.audit.infrastructure.models import AuditLog
from app.modules.jobs.domain.model import JobStatus
from app.modules.jobs.infrastructure.models import ProcessingJob
from app.modules.ocr.domain.events import CorrectionSaved
from app.modules.search.domain.normalize import fold, normalize_query
from app.shared.db import utcnow
from app.shared.events import bus
from tests.conftest import make_pdf, make_png, run_all_jobs, upload


def _processed(seed, login, enqueued, data, name, title=None, user="officer"):
    doc_id = upload(login(user), seed["category"].id, data, name, title=title).json()["document_id"]
    run_all_jobs(enqueued)
    return doc_id


def test_fold_keeps_length():
    text = "Hợp ĐỒNG số 12\nđã ký"
    assert fold(text) == "hop dong so 12 da ky"
    assert len(fold(text)) == len(text)
    assert normalize_query("  HỢP   đồng ") == "hop dong"


def test_correction_versions_and_409(seed, login, db, fake_engine, enqueued):
    doc_id = _processed(seed, login, enqueued, make_png(), "a.png")
    c = login("officer")
    page = c.get(f"/api/documents/{doc_id}/pages/1").json()
    assert page["version"] == 0
    assert page["can_edit"]
    assert float(page["confidence"]) == 85.0
    raw = page["raw_text"]
    saved = []
    bus.subscribe(CorrectionSaved, saved.append)
    r1 = c.put(f"/api/documents/{doc_id}/pages/1/correction", json={"corrected_text": "Hợp đồng 1", "base_version": 0})
    assert r1.status_code == 200
    assert r1.json()["version"] == 1
    assert len(saved) == 1
    stale = c.put(f"/api/documents/{doc_id}/pages/1/correction", json={"corrected_text": "B", "base_version": 0})
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERSION_CONFLICT"
    assert stale.json()["error"]["details"]["current_version"] == 1
    page = c.get(f"/api/documents/{doc_id}/pages/1").json()
    assert page["version"] == 1
    assert page["effective_text"] == "Hợp đồng 1"
    assert page["raw_text"] == raw
    same = c.put(
        f"/api/documents/{doc_id}/pages/1/correction", json={"corrected_text": "Hợp đồng 1", "base_version": 1}
    )
    assert same.status_code == 422
    assert db.scalar(select(AuditLog).where(AuditLog.action == "edit_ocr"))
    assert c.get(f"/api/documents/{doc_id}").json()["approval_status"] == "draft"
    assert (
        login("approver")
        .put(f"/api/documents/{doc_id}/pages/1/correction", json={"corrected_text": "x", "base_version": 1})
        .status_code
        == 403
    )


def test_search_accent_insensitive_grouped(seed, login, fake_engine, enqueued):
    doc_id = _processed(
        seed, login, enqueued, make_pdf(["Biên bản nghiệm thu công trình"], pages=3), "bb.pdf", title="Biên bản"
    )
    c = login("officer")
    for q in ("nghiệm thu", "NGHIEM THU"):
        res = c.get("/api/search", params={"q": q}).json()
        assert res["total"] == 1, q
        hit = res["items"][0]
        assert hit["document_id"] == doc_id
        assert hit["category_name"] == "Hợp đồng"
        assert [p["page_number"] for p in hit["pages"]] == [1, 2, 3]
        p = hit["pages"][0]
        assert fold(p["snippet"][p["match_start"] : p["match_end"]]) == "nghiem thu"
    assert c.get("/api/search", params={"q": ""}).json()["items"] == []
    assert c.get("/api/search", params={"q": "khong-co-tu-nay"}).json()["total"] == 0


def test_search_scope_deleted_and_correction(seed, login, fake_engine, enqueued):
    doc_id = _processed(seed, login, enqueued, make_png(), "a.png")
    c = login("officer")
    assert c.get("/api/search", params={"q": "cong ty tnhh"}).json()["total"] == 1
    assert login("officerb").get("/api/search", params={"q": "cong ty tnhh"}).json()["total"] == 0
    c.put(
        f"/api/documents/{doc_id}/pages/1/correction", json={"corrected_text": "Công ty Cổ phần XYZ", "base_version": 0}
    )
    assert c.get("/api/search", params={"q": "cong ty tnhh"}).json()["total"] == 0
    assert c.get("/api/search", params={"q": "co phan xyz"}).json()["total"] == 1
    c.delete(f"/api/documents/{doc_id}")
    assert login("admin").get("/api/search", params={"q": "co phan xyz"}).json()["total"] == 0


def test_page_image_and_pages_list(seed, login, fake_engine, enqueued):
    doc_id = _processed(seed, login, enqueued, make_png(), "a.png")
    c = login("approver")
    assert c.get(f"/api/documents/{doc_id}/pages").json()[0]["ocr_status"] == "completed"
    img = c.get(f"/api/documents/{doc_id}/pages/1/image")
    assert img.status_code == 200
    assert img.content[:4] == b"\x89PNG"
    assert login("officerb").get(f"/api/documents/{doc_id}/pages/1/image").status_code == 403
    assert c.get(f"/api/documents/{doc_id}/pages/9").status_code == 404


def test_dashboard(seed, login, fake_engine, enqueued):
    stats = login("officer").get("/api/dashboard").json()
    assert stats["documents"] == 0
    assert stats["avg_confidence"] is None
    assert all(v == 0 for v in stats["extras"].values())  # số liệu P2 (nếu bật cờ) cũng là 0
    _processed(seed, login, enqueued, make_png(), "a.png")
    _processed(seed, login, enqueued, make_pdf(["abc"], pages=2), "b.pdf")
    stats = login("officer").get("/api/dashboard").json()
    assert stats["documents"] == 2
    assert stats["pages"] == 3
    assert stats["pages_ocr_done"] == 3
    assert stats["jobs_completed"] == 2
    assert stats["avg_confidence"] == 85.0
    assert {x["label"]: x["count"] for x in stats["by_job_status"]}["completed"] == 2
    assert stats["by_category"] == [{"label": "Hợp đồng", "count": 2}]
    assert login("officerb").get("/api/dashboard").json()["documents"] == 0
    assert login("admin").get("/api/dashboard").json()["documents"] == 2


def test_dashboard_job_counts_use_latest_job_per_document(seed, login, db, fake_engine, enqueued):
    """v0.18: tài liệu từng lỗi rồi Xử lý lại thành công không còn tính là "Job lỗi" (khớp danh sách khi bấm thẻ)."""
    doc_id = uuid.UUID(_processed(seed, login, enqueued, make_png(), "a.png"))

    def add_job(status: JobStatus, minutes: int) -> None:
        db.add(
            ProcessingJob(
                document_id=doc_id,
                kind="OCR",
                status=status,
                idempotency_key=f"test:{uuid.uuid4()}",
                queued_at=utcnow() + timedelta(minutes=minutes),
            )
        )
        db.commit()

    add_job(JobStatus.FAILED, -60)  # lần chạy lỗi TRƯỚC lần thành công
    stats = login("officer").get("/api/dashboard").json()
    assert (stats["jobs_completed"], stats["jobs_failed"], stats["jobs_in_progress"]) == (1, 0, 0)
    failed_docs = login("officer").get("/api/documents", params={"status": "failed"}).json()["total"]
    assert failed_docs == stats["jobs_failed"]

    add_job(JobStatus.FAILED, 60)  # lần chạy mới nhất lỗi
    stats = login("officer").get("/api/dashboard").json()
    assert (stats["jobs_completed"], stats["jobs_failed"]) == (0, 1)
    assert login("officer").get("/api/documents", params={"status": "failed"}).json()["total"] == 1

    add_job(JobStatus.QUEUED, 120)  # bấm Xử lý lại: đang chờ
    assert login("officer").get("/api/dashboard").json()["jobs_in_progress"] == 1


def test_dashboard_period_filter_by_upload_date_vietnam_time(seed, login, db, fake_engine, enqueued):
    """v0.18: lọc theo ngày tải lên (giờ Việt Nam, bao gồm 2 đầu); mọi số liệu cùng một tập tài liệu."""
    from datetime import UTC, datetime

    from app.modules.documents.infrastructure.models import Document

    nov = uuid.UUID(_processed(seed, login, enqueued, make_png(), "nov.png"))
    dec = uuid.UUID(_processed(seed, login, enqueued, make_pdf(["abc"], pages=2), "dec.pdf"))
    # 30/11 23:30 giờ VN = 16:30 UTC; 30/11 18:30 UTC = 01:30 sáng 01/12 giờ VN
    db.get(Document, nov).created_at = datetime(2026, 11, 30, 16, 30, tzinfo=UTC)
    db.get(Document, dec).created_at = datetime(2026, 11, 30, 18, 30, tzinfo=UTC)
    db.commit()
    c = login("officer")

    def stats(**params):
        r = c.get("/api/dashboard", params=params)
        assert r.status_code == 200, r.text
        return r.json()

    everything = stats()
    assert everything["documents"] == 2
    assert everything["date_from"] is None
    november = stats(date_from="2026-11-01", date_to="2026-11-30")
    assert (november["documents"], november["pages"], november["jobs_completed"]) == (1, 1, 1)
    assert november["avg_confidence"] == 85.0  # ảnh: có điểm
    december = stats(date_from="2026-12-01", date_to="2026-12-31")
    assert (december["documents"], december["pages"], december["jobs_completed"]) == (1, 2, 1)
    assert december["by_category"] == [{"label": "Hợp đồng", "count": 1}]
    assert december["date_from"] == "2026-12-01"
    assert december["date_to"] == "2026-12-31"
    assert stats(date_from="2026-12-01")["documents"] == 1  # chỉ "từ ngày"
    assert stats(date_to="2026-11-30")["documents"] == 1  # chỉ "đến ngày"
    assert stats(date_from="2025-01-01", date_to="2025-12-31")["documents"] == 0
    bad = c.get("/api/dashboard", params={"date_from": "2026-12-31", "date_to": "2026-12-01"})
    assert bad.status_code == 422


def test_list_filters(seed, login, fake_engine, enqueued):
    c = login("officer")
    for i in range(3):
        upload(c, seed["category"].id, make_pdf([f"tai lieu {i}"]), f"t{i}.pdf", title=f"Tài liệu {i}")
    assert c.get("/api/documents", params={"status": "queued"}).json()["total"] == 3
    run_all_jobs(enqueued)
    assert c.get("/api/documents", params={"status": "completed"}).json()["total"] == 3
    page = c.get("/api/documents", params={"page_size": 2, "page": 2}).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1
    assert c.get("/api/documents", params={"q": "liệu 1"}).json()["total"] == 1


def test_search_matches_title(seed, login, fake_engine, enqueued):
    """FR-06 v0.13: tìm theo nội dung khớp cả tên tài liệu; khớp cả hai xếp trước; vẫn lọc quyền."""
    only_title = _processed(seed, login, enqueued, make_png(), "a.png", title="Quyết định Khen thưởng")
    both = _processed(
        seed, login, enqueued, make_pdf(["Danh sách khen thưởng năm 2026"]), "b.pdf", title="Khen thưởng quý 3"
    )
    c = login("officer")
    res = c.get("/api/search", params={"q": "KHEN THUONG"}).json()
    assert res["total"] == 2
    first, second = res["items"]
    assert first["document_id"] == both
    assert first["title_match"]
    assert first["pages"]
    assert second["document_id"] == only_title
    assert second["title_match"]
    assert second["pages"] == []
    content_only = c.get("/api/search", params={"q": "danh sach"}).json()["items"]
    assert [h["title_match"] for h in content_only] == [False]
    assert login("officerb").get("/api/search", params={"q": "khen thuong"}).json()["total"] == 0
    c.delete(f"/api/documents/{only_title}")
    assert c.get("/api/search", params={"q": "khen thuong"}).json()["total"] == 1
