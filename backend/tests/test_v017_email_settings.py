"""v0.17: Admin cấu hình email trong "Cấu hình hệ thống" (mật khẩu SMTP mã hóa, nhập lại mật khẩu Admin, gửi thử)."""

import smtplib

import pytest
from sqlalchemy import select

from app.modules.audit.infrastructure.models import AuditLog
from app.modules.settings.application import email_config
from app.modules.settings.infrastructure.models import SystemSetting
from app.shared import email
from app.shared.config import settings
from tests.conftest import PASSWORD

URL = "/api/admin/settings/email"
SMTP_PASSWORD = "app-password-16ky"
BODY = {
    "host": "smtp.gmail.com",
    "port": 587,
    "security": "starttls",
    "username": "hethong@gmail.com",
    "password": SMTP_PASSWORD,
    "from_addr": "",
    "current_password": PASSWORD,
}


@pytest.fixture
def secret_key(monkeypatch):
    monkeypatch.setattr(settings, "SETTINGS_SECRET_KEY", "k" * 40)


class Mailbox:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        self.sent.append((to, subject))


class AuthFails:
    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        raise smtplib.SMTPAuthenticationError(535, b"bad credentials")


def test_requires_secret_key_and_admin(seed, login):
    admin = login("admin")
    view = admin.get(URL).json()
    assert view["source"] == "none"
    assert view["editable"] is False
    assert "password" not in view
    r = admin.put(URL, json=BODY)
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "SETTINGS_SECRET_KEY_MISSING"
    assert login("officer").get(URL).status_code == 403


def test_save_requires_admin_password_and_never_returns_smtp_password(seed, login, db, secret_key):
    admin = login("admin")
    wrong = admin.put(URL, json={**BODY, "current_password": "sai"})
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "WRONG_PASSWORD"
    r = admin.put(URL, json=BODY)
    assert r.status_code == 200, r.text
    view = r.json()
    assert view["source"] == "database"
    assert view["password_set"] is True
    assert view["host"] == "smtp.gmail.com"
    assert SMTP_PASSWORD not in r.text
    assert SMTP_PASSWORD not in admin.get(URL).text

    db.expire_all()
    row = db.get(SystemSetting, "email.smtp")
    assert SMTP_PASSWORD not in str(row.value)  # mật khẩu lưu dạng mã hóa
    cfg = email.effective_config()
    assert cfg.password == SMTP_PASSWORD
    assert cfg.sender == "hethong@gmail.com"
    assert email.email_enabled()

    logs = db.scalars(select(AuditLog).where(AuditLog.action == "update_email_settings")).all()
    assert [log.result for log in logs] == ["failure", "success"]
    assert all(SMTP_PASSWORD not in str(log.state_after) for log in logs)


def test_empty_password_keeps_saved_one(seed, login, secret_key):
    admin = login("admin")
    admin.put(URL, json=BODY)
    r = admin.put(URL, json={**BODY, "password": "", "host": "smtp.office365.com"})
    assert r.status_code == 200
    cfg = email.effective_config()
    assert cfg.host == "smtp.office365.com"
    assert cfg.password == SMTP_PASSWORD


def test_production_blocks_internal_hosts_ports_and_plaintext(seed, login, secret_key, monkeypatch):
    admin = login("admin")  # đăng nhập trước: production bật cookie Secure, TestClient (http) không gửi lại
    monkeypatch.setattr(settings, "APP_ENV", "production")
    for change in (
        {"host": "redis"},
        {"host": "10.0.0.5"},
        {"host": "127.0.0.1"},
        {"port": 6379},
        {"security": "none"},
    ):
        r = admin.put(URL, json={**BODY, **change})
        assert r.status_code == 422, change
    monkeypatch.setattr(email_config.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.1.2.3", 0))])
    r = admin.put(URL, json=BODY)
    assert r.status_code == 422
    assert r.json()["error"]["fields"] == {"host": "internal"}
    monkeypatch.setattr(email_config.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("142.250.4.108", 0))])
    assert admin.put(URL, json=BODY).status_code == 200


def test_send_test_mail(seed, login, db, secret_key):
    admin = login("admin")
    assert admin.post(f"{URL}/test").json()["error"]["code"] == "EMAIL_NOT_CONFIGURED"
    admin.put(URL, json=BODY)
    box = Mailbox()
    email.set_email_sender(box)
    try:
        r = admin.post(f"{URL}/test")
        assert r.status_code == 200
        assert r.json() == {"sent_to": "admin@test.vn"}
        assert box.sent == [("admin@test.vn", "Thư thử cấu hình email")]
        email.set_email_sender(AuthFails())
        r = admin.post(f"{URL}/test")
        assert r.status_code == 502
        assert r.json()["error"]["code"] == "EMAIL_TEST_FAILED"
        assert "sai tài khoản hoặc mật khẩu SMTP" in r.json()["error"]["message"]
    finally:
        email.set_email_sender(None)


def test_change_notifies_admins_with_old_config(seed, login, secret_key, monkeypatch):
    sent: list[tuple[str, str]] = []

    class Capture:
        def __init__(self, config, timeout=20):
            self.config = config

        def send(self, to, subject, text, html=None):
            sent.append((self.config.host, to))

    monkeypatch.setattr(email_config, "SmtpEmailSender", Capture)
    admin = login("admin")
    admin.put(URL, json=BODY)  # trước đó chưa có cấu hình nào: không có gì để báo
    assert sent == []
    admin.put(URL, json={**BODY, "host": "smtp.la-may-chu-la.example"})
    assert sent == [("smtp.gmail.com", "admin@test.vn")]  # báo bằng cấu hình CŨ


def test_reset_to_env_requires_password(seed, login, secret_key):
    admin = login("admin")
    admin.put(URL, json=BODY)
    assert admin.post(f"{URL}/reset", json={"current_password": "sai"}).status_code == 400
    r = admin.post(f"{URL}/reset", json={"current_password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["source"] == "none"
    assert email.effective_config() is None


def test_changed_secret_key_falls_back_to_env(seed, login, secret_key, monkeypatch):
    login("admin").put(URL, json=BODY)
    monkeypatch.setattr(settings, "SETTINGS_SECRET_KEY", "z" * 40)
    assert email.effective_config() is None  # không giải mã được: dùng .env (ở đây chưa đặt) thay vì lỗi
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.env.example")
    assert email.effective_config().host == "smtp.env.example"
