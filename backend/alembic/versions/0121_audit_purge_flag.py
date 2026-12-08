"""v0.21.1: trigger append-only của audit_logs cho phép XÓA khi hệ thống bật cờ dọn trong giao dịch.

Trigger từ 0001 chặn mọi DELETE nên các tác vụ dọn hợp lệ thêm sau đó đều lỗi trên PostgreSQL (test dùng
create_all không có trigger nên không phát hiện): dọn audit quá hạn (FR-14, v0.13), xóa nhật ký tài liệu khi xóa vĩnh
viễn (D-16, v0.14 - kể cả thùng rác tự dọn và Admin "Xóa ngay"/"Dọn sạch"). Giờ DELETE được phép khi
current_setting('app.audit_purge') = 'on' - chỉ app.modules.audit.application.retention bật cờ này, bằng
set_config(..., is_local=true) nên tự hết khi giao dịch kết thúc. UPDATE vẫn chỉ cho phép do FK ON DELETE SET NULL.

Revision ID: 0121
Revises: 0120
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0121"
down_revision: str | None = "0120"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AUDIT_APPEND_ONLY_SQL = """
CREATE OR REPLACE FUNCTION fn_audit_logs_append_only() RETURNS trigger AS $$
BEGIN
    -- Dọn hợp lệ do hệ thống bật cờ trong giao dịch (audit.application.retention): dọn theo thời hạn, xóa nhật ký
    -- của tài liệu bị xóa vĩnh viễn.
    IF TG_OP = 'DELETE' AND current_setting('app.audit_purge', true) = 'on' THEN
        RETURN OLD;
    END IF;
    -- Cho phép duy nhất UPDATE do khóa ngoại ON DELETE SET NULL (purge tài liệu, FR-07):
    -- chỉ user_id/document_id đổi sang NULL, mọi cột khác giữ nguyên.
    IF TG_OP = 'UPDATE'
       AND (NEW.user_id IS NULL OR NEW.user_id IS NOT DISTINCT FROM OLD.user_id)
       AND (NEW.document_id IS NULL OR NEW.document_id IS NOT DISTINCT FROM OLD.document_id)
       AND (to_jsonb(NEW) - 'user_id' - 'document_id') = (to_jsonb(OLD) - 'user_id' - 'document_id')
    THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'audit_logs chỉ cho phép thêm mới (append-only)';
END;
$$ LANGUAGE plpgsql;
"""

OLD_SQL = """
CREATE OR REPLACE FUNCTION fn_audit_logs_append_only() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'UPDATE'
       AND (NEW.user_id IS NULL OR NEW.user_id IS NOT DISTINCT FROM OLD.user_id)
       AND (NEW.document_id IS NULL OR NEW.document_id IS NOT DISTINCT FROM OLD.document_id)
       AND (to_jsonb(NEW) - 'user_id' - 'document_id') = (to_jsonb(OLD) - 'user_id' - 'document_id')
    THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'audit_logs chỉ cho phép thêm mới (append-only)';
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(AUDIT_APPEND_ONLY_SQL)


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(OLD_SQL)
