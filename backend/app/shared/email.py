"""Cổng gửi email EmailSender (FR-18, SDD v0.13; Đặc tả đề tài v0.13 mục 4.3).

Cấu hình SMTP hiệu lực (v0.17), theo thứ tự ưu tiên:
1. Cấu hình Admin lưu trong "Cấu hình hệ thống" (module settings đăng ký qua set_config_provider; mật khẩu mã hóa).
2. Biến SMTP_* trong .env (Gmail: smtp.gmail.com:587 + app password; dev: Mailpit localhost:1025).
Không có cấu hình nào thì email_enabled() = False và các tính năng gửi email (chia sẻ ra ngoài, quên mật khẩu,
nhắc hiệu lực) bị ẩn/tắt. Mật khẩu SMTP chỉ nằm ở backend, không bao giờ trả ra client.
"""

import logging
import smtplib
import ssl
from collections.abc import Callable
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Literal, Protocol

from app.shared.config import settings

logger = logging.getLogger(__name__)

Security = Literal["starttls", "ssl", "none"]


@dataclass(frozen=True)
class SmtpConfig:
    host: str
    port: int
    security: Security
    username: str
    password: str
    from_addr: str

    @property
    def sender(self) -> str:
        return self.from_addr or self.username


class EmailSender(Protocol):
    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None: ...


class SmtpEmailSender:
    def __init__(self, config: SmtpConfig, timeout: int = 20) -> None:
        self.config = config
        self.timeout = timeout

    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        cfg = self.config
        msg = EmailMessage()
        msg["From"] = cfg.sender
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(text)
        if html:
            msg.add_alternative(html, subtype="html")
        context = ssl.create_default_context()
        if cfg.security == "ssl":
            with smtplib.SMTP_SSL(cfg.host, cfg.port, context=context, timeout=self.timeout) as s:
                self._login_send(s, msg)
        else:
            with smtplib.SMTP(cfg.host, cfg.port, timeout=self.timeout) as s:
                if cfg.security == "starttls":
                    s.starttls(context=context)
                self._login_send(s, msg)

    def _login_send(self, s: smtplib.SMTP, msg: EmailMessage) -> None:
        if self.config.username:
            s.login(self.config.username, self.config.password)
        s.send_message(msg)


def env_config() -> SmtpConfig | None:
    """Cấu hình từ biến SMTP_* trong .env; None nếu chưa đặt SMTP_HOST."""
    if not settings.SMTP_HOST:
        return None
    security: Security = "ssl" if settings.SMTP_SSL else ("starttls" if settings.SMTP_STARTTLS else "none")
    return SmtpConfig(
        host=settings.SMTP_HOST,
        port=settings.SMTP_PORT,
        security=security,
        username=settings.SMTP_USER,
        password=settings.SMTP_PASSWORD,
        from_addr=settings.SMTP_FROM,
    )


_override: EmailSender | None = None
_provider: Callable[[], SmtpConfig | None] | None = None


def set_config_provider(provider: Callable[[], SmtpConfig | None] | None) -> None:
    """Module settings đăng ký nguồn cấu hình do Admin lưu (registry.activate đặt lại mỗi lần nạp module)."""
    global _provider
    _provider = provider


def effective_config() -> SmtpConfig | None:
    if _provider is not None:
        try:
            cfg = _provider()
        except Exception:  # CSDL tạm lỗi: dùng .env thay vì làm hỏng tính năng
            logger.exception("Không đọc được cấu hình email trong CSDL, dùng cấu hình .env")
            cfg = None
        if cfg is not None:
            return cfg
    return env_config()


def email_enabled() -> bool:
    return _override is not None or effective_config() is not None


def get_email_sender() -> EmailSender:
    if _override is not None:
        return _override
    cfg = effective_config()
    if cfg is None:
        raise RuntimeError("Chưa cấu hình gửi email (SMTP)")
    return SmtpEmailSender(cfg)


def set_email_sender(sender: EmailSender | None) -> None:
    """Thay sender (test dùng sender giả ghi lại thư)."""
    global _override
    _override = sender
