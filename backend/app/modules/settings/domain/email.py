"""Quy tắc cấu hình email do Admin đặt (v0.17). Python thuần (R3).

Chống dùng form cấu hình để dò mạng nội bộ (SSRF): ở production chỉ cho cổng SMTP chuẩn và máy chủ có địa chỉ công
khai (không phải tên dịch vụ Docker như "redis", không phải IP nội bộ/loopback). Môi trường dev cho thêm cổng 1025 và
máy chủ nội bộ (Mailpit).
"""

import ipaddress
import re

KEY = "email.smtp"
SECURITY_CHOICES = ("starttls", "ssl", "none")
PRODUCTION_PORTS = frozenset({25, 465, 587, 2525})
DEV_EXTRA_PORTS = frozenset({1025})
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$")
LABEL_RE = re.compile(r"^[A-Za-z0-9-]{1,63}$")  # một nhãn của tên miền (kiểm từng nhãn: không regex lồng nhau)


def valid_hostname(host: str) -> bool:
    labels = host.split(".")
    return all(LABEL_RE.match(lb) and not lb.startswith("-") and not lb.endswith("-") for lb in labels)


def is_public_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    return not (
        ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified
    )


def violations(
    host: str, port: int, security: str, username: str, from_addr: str, *, production: bool
) -> dict[str, str]:
    """Lỗi theo trường (rỗng = hợp lệ). Kiểm tra địa chỉ phân giải DNS làm ở tầng application."""
    errors: dict[str, str] = {}
    host = host.strip()
    if not host or len(host) > 253:
        errors["host"] = "Nhập máy chủ SMTP"
    else:
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            literal = None
        if literal is None and not valid_hostname(host):
            errors["host"] = "Tên máy chủ không hợp lệ"
        elif production and literal is not None and not is_public_ip(host):
            errors["host"] = "Không dùng địa chỉ nội bộ làm máy chủ SMTP"
        elif production and literal is None and "." not in host:
            errors["host"] = "Nhập tên miền đầy đủ của máy chủ SMTP (vd. smtp.gmail.com)"
    allowed = PRODUCTION_PORTS if production else PRODUCTION_PORTS | DEV_EXTRA_PORTS
    if port not in allowed:
        errors["port"] = "Cổng SMTP phải là " + ", ".join(str(p) for p in sorted(allowed))
    if security not in SECURITY_CHOICES:
        errors["security"] = "Kiểu bảo mật phải là starttls, ssl hoặc none"
    elif production and security == "none":
        errors["security"] = "Môi trường thật phải mã hóa kết nối (STARTTLS hoặc SSL)"
    if len(username) > 255:
        errors["username"] = "Tài khoản quá dài"
    sender = from_addr.strip() or username.strip()
    if not sender or not EMAIL_RE.match(sender) or len(sender) > 255:
        errors["from_addr"] = "Email gửi đi không hợp lệ (nhập Email gửi đi hoặc Tài khoản dạng email)"
    return errors
