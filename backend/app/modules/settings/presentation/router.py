"""API cấu hình hệ thống (SDD v0.13 mục 7.1, FR-14):
GET/PUT /api/admin/settings   chỉ Admin; trash_retention_days 1-365, audit_retention_days 180-3650,
                              job_retention_days 7-365 (v0.18), trash_log_retention_days 1-3650 (v0.21),
                              notification_retention_days 7-365 (v0.25)
                              (ngoài khoảng 422)

v0.17 cấu hình email (chỉ Admin; ghi phải nhập lại mật khẩu Admin; mật khẩu SMTP không bao giờ trả về):
GET  /api/admin/settings/email         cấu hình hiệu lực (nguồn: database | env | none)
PUT  /api/admin/settings/email         lưu cấu hình vào CSDL (mật khẩu SMTP mã hóa; trống = giữ mật khẩu đang lưu)
POST /api/admin/settings/email/reset   xóa cấu hình trong CSDL, quay về SMTP_* của .env
POST /api/admin/settings/email/test    gửi thư thử tới email của Admin đang đăng nhập
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.modules.auth.presentation.deps import Ctx, CurrentPrincipal, DbSession, require_roles
from app.modules.settings.application import email_config, retention

router = APIRouter(prefix="/api/admin/settings", tags=["settings"], dependencies=[Depends(require_roles("ADMIN"))])


class SettingsOut(BaseModel):
    trash_retention_days: int = Field(description="Số ngày giữ tài liệu trong thùng rác trước khi xóa cứng")
    audit_retention_days: int = Field(description="Số ngày lưu audit log (tối thiểu 180)")
    job_retention_days: int = Field(
        description="Số ngày lưu job đã kết thúc trong Hàng đợi xử lý (7-365; luôn giữ job mới nhất của tài liệu)"
    )
    trash_log_retention_days: int = Field(
        description="Số ngày giữ nhật ký tài liệu đã xóa vĩnh viễn khỏi thùng rác (1-3650), sau đó tự xóa"
    )
    notification_retention_days: int = Field(
        description="Số ngày giữ thông báo đã đọc (7-365, mặc định 90), tính từ lúc tạo; thông báo chưa đọc được giữ"
    )


class SettingsIn(BaseModel):
    trash_retention_days: int | None = None
    audit_retention_days: int | None = None
    job_retention_days: int | None = None
    trash_log_retention_days: int | None = None
    notification_retention_days: int | None = None


@router.get("", response_model=SettingsOut)
def get_settings(db: DbSession, principal: CurrentPrincipal) -> SettingsOut:
    return SettingsOut(**retention.get_retention(db))


@router.put("", response_model=SettingsOut)
def put_settings(data: SettingsIn, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> SettingsOut:
    return SettingsOut(**retention.update_retention(db, principal, data.model_dump(exclude_none=True), ctx))


class EmailSettingsOut(BaseModel):
    source: Literal["database", "env", "none"] = Field(
        description="database: Admin đã lưu trên giao diện; env: đang dùng SMTP_* của .env; none: chưa cấu hình"
    )
    editable: bool = Field(description="Server đã đặt SETTINGS_SECRET_KEY: lưu được cấu hình trên giao diện")
    env_configured: bool = Field(description="Có cấu hình SMTP_* trong .env (dùng khi quay về mặc định)")
    host: str
    port: int
    security: Literal["starttls", "ssl", "none"]
    username: str
    from_addr: str
    password_set: bool = Field(description="Đã có mật khẩu SMTP (mật khẩu không bao giờ được trả về)")
    updated_at: datetime | None


class EmailSettingsIn(BaseModel):
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    security: Literal["starttls", "ssl", "none"]
    username: str = Field(default="", max_length=255)
    password: str = Field(default="", max_length=512, description="Trống = giữ mật khẩu SMTP đang lưu")
    from_addr: str = Field(default="", max_length=255)
    current_password: str = Field(min_length=1, max_length=128, description="Mật khẩu của Admin đang đăng nhập")


class ConfirmIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128, description="Mật khẩu của Admin đang đăng nhập")


class TestEmailOut(BaseModel):
    sent_to: str


def _email_out(db: DbSession) -> EmailSettingsOut:
    v = email_config.get_view(db)
    return EmailSettingsOut(**v.__dict__)


@router.get("/email", response_model=EmailSettingsOut)
def get_email_settings(db: DbSession, principal: CurrentPrincipal) -> EmailSettingsOut:
    """Cấu hình email hiệu lực; không có mật khẩu SMTP."""
    return _email_out(db)


@router.put("/email", response_model=EmailSettingsOut)
def put_email_settings(data: EmailSettingsIn, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> EmailSettingsOut:
    """Lưu cấu hình email. 400 WRONG_PASSWORD (sai mật khẩu xác nhận), 422 (cấu hình không hợp lệ),
    503 SETTINGS_SECRET_KEY_MISSING (server chưa đặt khóa mã hóa)."""
    email_config.update(db, principal, data.model_dump(exclude={"current_password"}), data.current_password, ctx)
    return _email_out(db)


@router.post("/email/reset", response_model=EmailSettingsOut)
def reset_email_settings(data: ConfirmIn, db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> EmailSettingsOut:
    """Xóa cấu hình email trên giao diện, quay về cấu hình SMTP_* của .env."""
    email_config.reset_to_env(db, principal, data.current_password, ctx)
    return _email_out(db)


@router.post("/email/test", response_model=TestEmailOut)
def test_email_settings(db: DbSession, principal: CurrentPrincipal, ctx: Ctx) -> TestEmailOut:
    """Gửi thư thử bằng cấu hình hiệu lực; 502 EMAIL_TEST_FAILED kèm lý do nếu không gửi được."""
    return TestEmailOut(sent_to=email_config.send_test(db, principal, ctx))
