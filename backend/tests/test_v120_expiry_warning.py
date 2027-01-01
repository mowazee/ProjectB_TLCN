"""v1.2.0 (FR-19): cảnh báo tài liệu sắp hết hiệu lực - người nhận, nhắc lần cuối, bộ lọc, số đếm ở Tổng quan."""

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import select, update

from app.modules.documents.application import validity
from app.modules.documents.domain.validity import expires_in_days
from app.modules.documents.infrastructure.models import Document
from app.modules.notifications.infrastructure.models import Notification
from app.modules.users.infrastructure.models import User
from tests.conftest import VALID, make_pdf, upload

F = "workflow,notifications"


def _doc(seed, c, title, left=None, db=None):
    doc_id = upload(c, seed["category"].id, make_pdf([title]), f"{title}.pdf", title=title).json()["document_id"]
    if left is not None:
        _until(db, doc_id, left)
    return doc_id


def _until(db, doc_id, left):
    db.execute(
        update(Document)
        .where(Document.id == uuid.UUID(doc_id))
        .values(validity_status="effective_until", valid_until=validity.today() + timedelta(days=left))
    )
    db.commit()


def _received(db):
    db.rollback()
    rows = db.execute(
        select(User.username, Notification.message)
        .join(User, User.id == Notification.user_id)
        .where(Notification.type == "validity.expiring")
    ).all()
    return sorted((u, m) for u, m in rows)


@pytest.mark.parametrize(("left", "expected"), [(-1, None), (0, 0), (1, 1), (7, 7), (8, None)])
def test_expires_in_days_window(left, expected):
    day = date(2027, 1, 1)
    assert expires_in_days("effective_until", day + timedelta(days=left), day, 7) == expected
    assert expires_in_days("effective", None, day, 7) is None


def test_reminds_owner_and_department_reviewers_at_seven_and_one_day(seed, login, db, monkeypatch):
    owner = login("officer", features=F)
    _doc(seed, owner, "Giấy phép", 7, db)
    _doc(seed, owner, "Còn lâu", 8, db)
    assert validity.run_scheduled()["reminded"] == 1
    first = _received(db)
    assert [u for u, _ in first] == ["approver", "officer"]  # không báo Kiểm duyệt viên phòng khác, Admin
    assert all("Giấy phép" in m and "còn 7 ngày" in m for _, m in first)
    assert validity.run_scheduled()["reminded"] == 0

    start = validity.today()
    monkeypatch.setattr(validity, "today", lambda: start + timedelta(days=5))
    assert validity.run_scheduled()["reminded"] == 1  # chỉ "Còn lâu" (còn 3 ngày); Giấy phép còn 2 ngày: chưa nhắc lại
    monkeypatch.setattr(validity, "today", lambda: start + timedelta(days=6))
    assert validity.run_scheduled()["reminded"] == 1  # Giấy phép còn 1 ngày: nhắc lần cuối
    assert sum("Giấy phép" in m and "còn 1 ngày" in m for _, m in _received(db)) == 2
    assert validity.run_scheduled()["reminded"] == 0


def test_short_deadline_is_reminded_once(seed, login, db):
    _doc(seed, login("officer", features=F), "Gấp", 0, db)
    assert validity.run_scheduled()["reminded"] == 1
    assert validity.run_scheduled()["reminded"] == 0
    assert all("hôm nay là ngày cuối" in m for _, m in _received(db))


def test_falls_back_to_admin_when_department_has_no_reviewer(seed, login, db):
    _doc(seed, login("officer", features=F), "Phòng trống", 3, db)
    db.execute(update(User).where(User.username == "approver").values(is_active=False))
    db.commit()
    validity.run_scheduled()
    assert [u for u, _ in _received(db)] == ["admin", "officer"]


def test_filter_badge_and_dashboard_count_match(seed, login, db):
    owner, approver = login("officer", features=F), login("approver", features=F)
    other = login("officerb", features=F)
    today_, week = _doc(seed, owner, "Hôm nay", 0, db), _doc(seed, owner, "Bảy ngày", 7, db)
    _doc(seed, owner, "Tám ngày", 8, db)
    _doc(seed, owner, "Đã qua", -1, db)
    _doc(seed, owner, "Không hạn")
    gone = _doc(seed, owner, "Thùng rác", 2, db)
    assert owner.delete(f"/api/documents/{gone}").status_code == 204
    found = owner.get("/api/documents", params={"validity": "expiring"}).json()["items"]
    assert {d["id"]: d["expires_in_days"] for d in found} == {today_: 0, week: 7}
    assert {d["title"]: d["expires_in_days"] for d in owner.get("/api/documents").json()["items"]}["Tám ngày"] is None
    # số đếm theo phạm vi xem, không theo khoảng thời gian đang lọc
    assert owner.get("/api/dashboard", params={"date_to": "2020-01-01"}).json()["documents_expiring"] == 2
    assert approver.get("/api/dashboard").json()["documents_expiring"] == 2
    assert other.get("/api/dashboard").json()["documents_expiring"] == 0
    until = str(validity.today() + timedelta(days=4))
    body = {**VALID, "validity_status": "effective_until", "valid_until": until}
    assert owner.post(f"/api/documents/{week}/approval/submit", json=body).status_code == 200
    assert approver.get("/api/reviews").json()["items"][0]["expires_in_days"] == 4
