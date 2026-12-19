"""v0.25: tài liệu bị xóa (vào thùng rác) thì thông báo liên quan bị xóa theo; thông báo về chính việc xóa được giữ."""

from datetime import date, timedelta

from tests.conftest import VALID, make_pdf, upload


def _notes(client):
    return sorted((n["type"], n["message"]) for n in client.get("/api/notifications").json()["items"])


def test_deleting_document_removes_its_notifications(seed, login):
    f = "workflow,notifications"
    officer = login("officer", features=f)
    approver = login("approver", features=f)
    doc_id = upload(officer, seed["category"].id, make_pdf(["Xoa"]), "x.pdf", title="Hồ sơ xóa").json()["document_id"]
    keep_id = upload(officer, seed["category"].id, make_pdf(["Giu"]), "k.pdf", title="Hồ sơ giữ").json()["document_id"]
    assert officer.post(f"/api/documents/{doc_id}/approval/submit", json=VALID).status_code == 200
    assert approver.post(f"/api/documents/{doc_id}/approval/reject", json={"comments": "Thiếu"}).status_code == 200
    assert officer.post(f"/api/documents/{keep_id}/approval/submit", json=VALID).status_code == 200
    assert [t for t, _ in _notes(approver)] == ["approval.submit", "approval.submit"]
    assert [t for t, _ in _notes(officer)] == ["approval.reject"]

    assert officer.delete(f"/api/documents/{doc_id}").status_code == 204

    assert _notes(approver) == [("approval.submit", "'Hồ sơ giữ'")]  # chỉ còn thông báo của tài liệu khác
    bell = approver.get("/api/notifications").json()
    assert bell["total"] == 1
    assert bell["unread"] == 1
    assert _notes(officer) == []

    # Khôi phục không đưa thông báo cũ trở lại
    assert officer.post(f"/api/documents/{doc_id}/restore").status_code == 200
    assert len(_notes(approver)) == 1


def test_borrow_notice_about_deletion_is_kept(seed, login):
    f = "borrowing,notifications"
    admin = login("admin", features=f)
    officer = login("officer", features=f)
    approver = login("approver", features=f)
    loc = admin.post("/api/storage-locations", json={"name": "Kho A", "code": "kho-a"}).json()
    doc_id = upload(officer, seed["category"].id, make_pdf(["Muon"]), "m.pdf", title="Hồ sơ mượn").json()["document_id"]
    officer.put(f"/api/documents/{doc_id}/storage-location", json={"storage_location_id": loc["id"]})
    d = date.today()
    body = {"document_id": doc_id, "from_date": str(d + timedelta(1)), "to_date": str(d + timedelta(2))}
    r = officer.post("/api/borrow-requests", json=body)
    assert r.status_code in (200, 201), r.text
    assert [t for t, _ in _notes(approver)] == ["borrow.created"]

    assert admin.delete(f"/api/documents/{doc_id}", params={"confirm_borrows": "true"}).status_code == 204

    assert _notes(approver) == []  # yêu cầu mượn của tài liệu đã xóa không còn trong chuông
    # Người mượn vẫn được báo yêu cầu bị từ chối vì tài liệu đã bị xóa
    assert _notes(officer) == [("borrow.reject", "'Hồ sơ mượn' đã bị xóa nên yêu cầu mượn bị từ chối")]


def test_read_notifications_purged_after_retention(seed, login, db):
    from app.modules.notifications.application.service import purge_read_notifications
    from app.modules.notifications.infrastructure.models import Notification
    from app.shared.db import utcnow

    uid = seed["officer"].id
    now = utcnow()

    def add(title, days_ago, read):
        db.add(
            Notification(user_id=uid, title=title, type="x", is_read=read, created_at=now - timedelta(days=days_ago))
        )

    add("đã đọc, cũ", 91, True)
    add("chưa đọc, cũ", 200, False)
    add("đã đọc, mới", 89, True)
    db.commit()

    assert purge_read_notifications() == 1  # mặc định 90 ngày
    titles = sorted(
        n["title"] for n in login("officer", features="notifications").get("/api/notifications").json()["items"]
    )
    assert titles == ["chưa đọc, cũ", "đã đọc, mới"]

    admin = login("admin")
    r = admin.put("/api/admin/settings", json={"notification_retention_days": 30})
    assert r.status_code == 200
    assert r.json()["notification_retention_days"] == 30
    assert purge_read_notifications() == 1
    assert purge_read_notifications() == 0
