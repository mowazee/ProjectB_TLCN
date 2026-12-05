"""Mã hóa bí mật lưu trong CSDL (v0.17: mật khẩu SMTP trong Cấu hình hệ thống).

Khóa lấy từ SETTINGS_SECRET_KEY trong .env (KHÔNG lưu trong CSDL): lộ bản sao lưu CSDL mà không có .env thì không
giải mã được. Dùng Fernet (AES-128-CBC + HMAC-SHA256); khóa Fernet dẫn xuất từ chuỗi bí mật bằng SHA-256 để người
cài chỉ cần đặt một chuỗi ngẫu nhiên đủ dài (vd. openssl rand -hex 32).
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.shared.config import settings

MIN_KEY_LENGTH = 24  # chuỗi ngẫu nhiên 24 ký tự (scripts/docker_start.ps1) ~140 bit


class SecretKeyMissingError(RuntimeError):
    pass


def secrets_enabled() -> bool:
    return len(settings.SETTINGS_SECRET_KEY) >= MIN_KEY_LENGTH


def _fernet() -> Fernet:
    if not secrets_enabled():
        raise SecretKeyMissingError(f"SETTINGS_SECRET_KEY chưa đặt hoặc ngắn hơn {MIN_KEY_LENGTH} ký tự")
    digest = hashlib.sha256(settings.SETTINGS_SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt_secret(token: str) -> str | None:
    """None nếu không giải mã được (đổi SETTINGS_SECRET_KEY, dữ liệu hỏng)."""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, SecretKeyMissingError, ValueError):
        return None
