"""Cấu hình email trong "Cấu hình hệ thống" (v0.17): Admin đổi máy chủ SMTP trên giao diện, không cần sửa .env.

- Lưu ở system_settings (key email.smtp); mật khẩu SMTP mã hóa bằng SETTINGS_SECRET_KEY (shared.security.crypto),
  không bao giờ trả ra client. Chưa có cấu hình trong CSDL thì dùng SMTP_* của .env (shared.email.effective_config).
- Lưu / quay về .env phải nhập lại mật khẩu của Admin (sai quá LOGIN_MAX_FAILURES lần trong cửa sổ -> 429).
- Production: chỉ cổng SMTP chuẩn, máy chủ phải phân giải ra địa chỉ công khai (chống dò mạng nội bộ), bắt buộc mã hóa.
- Mỗi thay đổi ghi audit (không có mật khẩu) và gửi thư báo tới các Admin bằng cấu hình CŨ (biết ngay nếu tài khoản
  Admin bị chiếm và cấu hình bị trỏ sang máy chủ lạ).
"""

import logging
import smtplib
import socket
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.settings.domain.email import KEY, is_public_ip, violations
from app.modules.settings.infrastructure.models import SystemSetting
from app.modules.users.application.queries import (
    active_emails,
    user_email,
    user_ids_with_roles,
    verify_user_password,
)
from app.shared.config import settings
from app.shared.context import Principal, RequestContext
from app.shared.db import SessionLocal, utcnow
from app.shared.email import SmtpConfig, SmtpEmailSender, effective_config, env_config, get_email_sender
from app.shared.errors import (
    AppError,
    InvalidInputError,
    PermissionDeniedError,
    TooManyRequestsError,
    UnprocessableError,
)
from app.shared.security.crypto import decrypt_secret, encrypt_secret, secrets_enabled
from app.shared.security.session import get_session_store

logger = logging.getLogger(__name__)


class SecretKeyNotConfiguredError(AppError):
    status_code = 503
    code = "SETTINGS_SECRET_KEY_MISSING"


class EmailTestFailedError(AppError):
    status_code = 502
    code = "EMAIL_TEST_FAILED"


@dataclass(frozen=True)
class EmailSettingsView:
    source: str  # database | env | none
    editable: bool  # đã đặt SETTINGS_SECRET_KEY
    env_configured: bool
    host: str
    port: int
    security: str
    username: str
    from_addr: str
    password_set: bool
    updated_at: datetime | None


def _field(name: str, code: str) -> dict[str, str]:
    """fields của lỗi 4xx; tách hàm để bandit B105 không nhầm {"..._password": "wrong"} là mật khẩu viết cứng."""
    return {name: code}


def _production() -> bool:
    return settings.APP_ENV == "production"


def _row(db: Session) -> SystemSetting | None:
    return db.get(SystemSetting, KEY)


def _from_row(value: dict[str, Any]) -> SmtpConfig | None:
    password = decrypt_secret(value["password_enc"]) if value.get("password_enc") else ""
    if password is None:  # đổi SETTINGS_SECRET_KEY: không giải mã được -> coi như chưa cấu hình, dùng .env
        logger.warning("Không giải mã được mật khẩu SMTP trong CSDL (SETTINGS_SECRET_KEY đã đổi?)")
        return None
    return SmtpConfig(
        host=value["host"],
        port=int(value["port"]),
        security=value["security"],
        username=value.get("username", ""),
        password=password,
        from_addr=value.get("from_addr", ""),
    )


def db_config(db: Session) -> SmtpConfig | None:
    row = _row(db)
    return _from_row(row.value) if row is not None and isinstance(row.value, dict) else None


def provider() -> SmtpConfig | None:
    """Đăng ký vào shared.email (module.setup): đọc cấu hình mỗi lần gửi -> API và worker luôn dùng bản mới nhất."""
    with SessionLocal() as db:
        return db_config(db)


def get_view(db: Session) -> EmailSettingsView:
    row = _row(db)
    env = env_config()
    cfg = _from_row(row.value) if row is not None and isinstance(row.value, dict) else None
    source = "database" if cfg is not None else ("env" if env is not None else "none")
    shown = cfg or env
    return EmailSettingsView(
        source=source,
        editable=secrets_enabled(),
        env_configured=env is not None,
        host=shown.host if shown else "",
        port=shown.port if shown else 587,
        security=shown.security if shown else "starttls",
        username=shown.username if shown else "",
        from_addr=shown.from_addr if shown else "",
        password_set=bool(shown and shown.password),
        updated_at=row.updated_at if cfg is not None and row is not None else None,
    )


def _require_admin(actor: Principal) -> None:
    if not actor.is_admin:
        raise PermissionDeniedError("Chỉ Quản trị viên được cấu hình email")


def _confirm_password(db: Session, actor: Principal, password: str, ctx: RequestContext, action: str) -> None:
    store = get_session_store()
    key = f"pwconfirm:{actor.id}"
    if not verify_user_password(db, actor.id, password):
        failures = store.incr(key, settings.LOGIN_WINDOW_SECONDS)
        record(
            db,
            action=action,
            module="settings",
            actor_id=actor.id,
            ctx=ctx,
            entity_type="system_settings",
            entity_id=KEY,
            success=False,
            after={"reason": "wrong_password"},
        )
        db.commit()
        if failures > settings.LOGIN_MAX_FAILURES:
            raise TooManyRequestsError("Nhập sai mật khẩu quá nhiều lần, vui lòng thử lại sau")
        raise InvalidInputError(
            "Mật khẩu xác nhận không đúng", code="WRONG_PASSWORD", fields=_field("current_password", "wrong")
        )
    if store.incr(key, settings.LOGIN_WINDOW_SECONDS) > settings.LOGIN_MAX_FAILURES + 1:
        raise TooManyRequestsError("Nhập sai mật khẩu quá nhiều lần, vui lòng thử lại sau")
    store.reset(key)


def _check_resolves_public(host: str) -> None:
    """Production: tên máy chủ phải phân giải ra địa chỉ công khai (không trỏ vào mạng nội bộ)."""
    if is_public_ip(host):
        return
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError as exc:
        raise UnprocessableError("Không tìm thấy máy chủ SMTP này", fields={"host": "unresolvable"}) from exc
    if not infos or any(not is_public_ip(str(info[4][0])) for info in infos):
        raise UnprocessableError("Máy chủ SMTP trỏ vào địa chỉ nội bộ, không được phép", fields={"host": "internal"})


def _summary(cfg: SmtpConfig | None) -> dict[str, Any] | None:
    if cfg is None:
        return None
    return {"host": cfg.host, "port": cfg.port, "security": cfg.security, "username": cfg.username, "from": cfg.sender}


def _notify_admins(db: Session, actor: Principal, old: SmtpConfig | None, what: str) -> None:
    """Báo các Admin bằng cấu hình CŨ (best-effort: lỗi gửi chỉ ghi log, không chặn thao tác)."""
    if old is None:
        return
    emails = sorted(set(active_emails(db, set(user_ids_with_roles(db, {"ADMIN"}))).values()))
    if not emails:
        return
    text = (
        f"Cấu hình email của hệ thống số hóa hồ sơ vừa được {what} bởi {actor.full_name} ({actor.username}) "
        f"lúc {utcnow():%H:%M %d/%m/%Y} (UTC).\n\n"
        "Nếu không phải bạn hoặc đồng nghiệp thực hiện, hãy đăng nhập, kiểm tra Cấu hình hệ thống và đổi mật khẩu "
        "tài khoản Quản trị viên ngay."
    )
    sender = SmtpEmailSender(old, timeout=10)
    for to in emails:
        try:
            sender.send(to, "Cấu hình email hệ thống đã thay đổi", text)
        except Exception as exc:
            logger.warning("Không gửi được thư báo đổi cấu hình email tới %s: %s", to, type(exc).__name__)


def _stored_secret(new_password: str, row: SystemSetting | None) -> str | None:
    """Bản mã hóa sẽ lưu: mật khẩu mới nếu có, không thì giữ bản đang lưu; None nếu chưa từng có mật khẩu."""
    if new_password:
        return encrypt_secret(new_password)
    if row is not None and isinstance(row.value, dict):
        return row.value.get("password_enc") or None
    return None


def update(db: Session, actor: Principal, data: dict[str, Any], current_password: str, ctx: RequestContext) -> None:
    """data: host, port, security, username, password (trống = giữ mật khẩu đang lưu), from_addr."""
    _require_admin(actor)
    if not secrets_enabled():
        raise SecretKeyNotConfiguredError(
            "Server chưa đặt SETTINGS_SECRET_KEY nên chưa lưu được cấu hình email trên giao diện"
        )
    _confirm_password(db, actor, current_password, ctx, "update_email_settings")
    host = str(data.get("host", "")).strip()
    port = int(data.get("port") or 0)
    security = str(data.get("security", "")).strip().lower()
    username = str(data.get("username") or "").strip()
    from_addr = str(data.get("from_addr") or "").strip()
    errors = violations(host, port, security, username, from_addr, production=_production())
    if errors:
        raise UnprocessableError("; ".join(errors.values()), fields={k: "invalid" for k in errors})
    if _production():
        _check_resolves_public(host)

    old = effective_config()
    row = _row(db)
    new_password = data.get("password") or ""
    password_enc = _stored_secret(new_password, row)
    if username and not password_enc:
        raise UnprocessableError("Nhập mật khẩu SMTP", fields=_field("password", "required"))
    value = {
        "host": host,
        "port": port,
        "security": security,
        "username": username,
        "password_enc": password_enc,
        "from_addr": from_addr,
    }
    if row is None:
        db.add(SystemSetting(key=KEY, value=value, updated_by=actor.id))
    else:
        row.value, row.updated_by = value, actor.id
    new_summary = {k: v for k, v in value.items() if k != "password_enc"}
    record(
        db,
        action="update_email_settings",
        module="settings",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="system_settings",
        entity_id=KEY,
        before=_summary(old),
        after={**new_summary, "password_changed": bool(new_password)},
    )
    db.commit()
    _notify_admins(db, actor, old, "thay đổi")


def reset_to_env(db: Session, actor: Principal, current_password: str, ctx: RequestContext) -> None:
    """Xóa cấu hình trong CSDL, quay về SMTP_* của .env."""
    _require_admin(actor)
    _confirm_password(db, actor, current_password, ctx, "reset_email_settings")
    row = _row(db)
    if row is None:
        return
    old = effective_config()
    db.delete(row)
    record(
        db,
        action="reset_email_settings",
        module="settings",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="system_settings",
        entity_id=KEY,
        before=_summary(old),
        after={"source": "env" if env_config() else "none"},
    )
    db.commit()
    _notify_admins(db, actor, old, "đưa về cấu hình mặc định của server")


def send_test(db: Session, actor: Principal, ctx: RequestContext) -> str:
    """Gửi thư thử tới email của Admin đang đăng nhập bằng cấu hình hiệu lực; trả địa chỉ đã gửi."""
    _require_admin(actor)
    to = user_email(db, actor.id)
    if not to:
        raise UnprocessableError("Tài khoản của bạn chưa có email để nhận thư thử")
    if effective_config() is None:
        raise UnprocessableError("Chưa có cấu hình email", code="EMAIL_NOT_CONFIGURED")
    store = get_session_store()
    if store.incr(f"email-test:{actor.id}", 60) > 5:
        raise TooManyRequestsError("Gửi thử quá nhiều lần, vui lòng đợi một phút")
    try:
        get_email_sender().send(
            to,
            "Thư thử cấu hình email",
            "Đây là thư thử từ Cấu hình hệ thống - hệ thống số hóa hồ sơ. Nhận được thư này nghĩa là cấu hình email "
            "đang hoạt động.",
        )
    except Exception as exc:
        record(
            db,
            action="test_email_settings",
            module="settings",
            actor_id=actor.id,
            ctx=ctx,
            entity_type="system_settings",
            entity_id=KEY,
            success=False,
            after={"error": type(exc).__name__},
        )
        db.commit()
        raise EmailTestFailedError(f"Không gửi được thư thử: {_explain(exc)}") from exc
    record(
        db,
        action="test_email_settings",
        module="settings",
        actor_id=actor.id,
        ctx=ctx,
        entity_type="system_settings",
        entity_id=KEY,
        after={"to": to},
    )
    db.commit()
    return to


def _explain(exc: Exception) -> str:
    """Lý do dễ hiểu, không lộ chi tiết nội bộ."""
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "sai tài khoản hoặc mật khẩu SMTP (Gmail cần App password)"
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return "máy chủ thư từ chối địa chỉ nhận"
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return "máy chủ thư từ chối địa chỉ gửi đi"
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "hết thời gian kết nối máy chủ SMTP (kiểm tra máy chủ, cổng)"
    if isinstance(exc, ConnectionRefusedError):
        return "máy chủ SMTP từ chối kết nối (kiểm tra cổng, kiểu bảo mật)"
    if isinstance(exc, socket.gaierror):
        return "không tìm thấy máy chủ SMTP"
    if isinstance(exc, smtplib.SMTPException):
        return f"lỗi SMTP ({type(exc).__name__})"
    return type(exc).__name__
