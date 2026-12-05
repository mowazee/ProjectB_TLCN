"""FR-14 (SDD v0.13): cấu hình hệ thống (lõi, luôn bật) - thời gian lưu thùng rác, audit log; v0.17: cấu hình email."""

from app.modules.settings.application import email_config
from app.modules.settings.application.retention import purge_audit
from app.modules.settings.presentation.router import router
from app.shared import email
from app.shared.config import settings
from app.shared.modules import ModuleSpec, Schedule


def _setup() -> None:
    email.set_config_provider(email_config.provider)  # v0.17: cấu hình email do Admin lưu được ưu tiên hơn .env


MODULE = ModuleSpec(
    name="settings",
    router=router,
    permissions=["settings:manage"],
    schedules={"purge_audit": Schedule(purge_audit, settings.PURGE_INTERVAL_SECONDS)},
    setup=_setup,
)
