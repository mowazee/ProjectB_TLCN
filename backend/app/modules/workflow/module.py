"""P2-01 duyệt/xuất bản: cờ "workflow". Thông báo qua Notifier (bật thêm cờ notifications)."""

from app.modules.dashboard.application.stats import register_contributor
from app.modules.documents.domain.events import DocumentRestored
from app.modules.workflow.application.approvals import (
    RETURNED_MARK,
    approval_marks,
    on_document_restored,
    pending_count,
    returned_document_ids,
)
from app.modules.workflow.presentation.router import router
from app.shared import document_marks
from app.shared.modules import ModuleSpec


def _setup() -> None:
    register_contributor(pending_count)
    document_marks.register(approval_marks, {RETURNED_MARK: returned_document_ids})


MODULE = ModuleSpec(
    name="workflow",
    feature="workflow",
    router=router,
    permissions=["approval:submit", "approval:decide"],
    event_handlers=[(DocumentRestored, on_document_restored)],
    setup=_setup,
)
