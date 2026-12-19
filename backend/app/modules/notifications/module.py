"""P2-07 notifications (dùng chung với P2-01): cờ "notifications"; cung cấp Notifier cho lõi."""

from app.modules.documents.domain.events import DocumentDeleted
from app.modules.notifications.application.service import (
    DbNotifier,
    on_document_deleted,
    purge_read_notifications,
)
from app.modules.notifications.presentation.router import router
from app.shared.config import settings
from app.shared.modules import ModuleSpec, Schedule
from app.shared.notify import set_notifier


def _setup() -> None:
    set_notifier(DbNotifier())


MODULE = ModuleSpec(
    name="notifications",
    feature="notifications",
    router=router,
    permissions=["notifications:read"],
    event_handlers=[(DocumentDeleted, on_document_deleted)],  # v0.25: xóa thông báo của tài liệu bị xóa
    schedules={  # v0.25: dọn thông báo đã đọc quá hạn lưu
        "purge_read_notifications": Schedule(purge_read_notifications, settings.PURGE_INTERVAL_SECONDS)
    },
    setup=_setup,
)
