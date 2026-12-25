-- =====================================================================
-- DATABASE SCHEMA - MVP + P2, phiên bản 1.0.0 - bản phát hành chính thức (25/12/2026); bổ sung 0126 cho v1.0.1 (26/12/2026)
-- Sinh từ Alembic (0001_core → 0126), KHÔNG sửa tay. Riêng phần dữ liệu của 0123-0126 viết lại bằng SQL
-- tương đương (Alembic --sql không chạy được bước đọc dữ liệu); CSDL mới thì các lệnh này không đổi dòng nào.
-- Đồng bộ: "0 - Đặc tả SDD v1.0.0" mục 6 và
--          "3 - Các lược đồ usecase_sequence_erd_database v1.0.0" (ERD, 24 bảng)
-- Tạo lại (trong backend/, PowerShell):
--   $env:DATABASE_URL="postgresql+psycopg://u:p@localhost/db"
--   .venv\Scripts\alembic.exe upgrade head --sql > "..\document\4 - Scrip Dtabase PostrgreeSQL_v1.0.0.sql"
--   (rồi chép lại khối chú thích này lên đầu file)
-- Thay đổi so với bản v0.5 (bản đó chỉ có phần MVP, revision 0001):
--   + 5 bảng P2: document_approvals (0101), notifications (0102),
--     document_extracted_fields (0103), storage_locations + borrow_requests (0104)
--   + documents.storage_location_id (0104); processing_jobs.kind thêm
--     EXTRACT, CLASSIFY, BULK_IMPORT (0105); notifications.message, link_url (0106)
--   + processing_jobs.document_id cho phép NULL (job cấp lô BULK_IMPORT)
--   + trigger audit append-only cho phép ON DELETE SET NULL khi purge (FR-07)
-- v0.7: thêm vai trò VIEWER - Người dùng thông thường (0107, chỉ dữ liệu, không đổi bảng).
-- v0.8: chia sẻ tài liệu đã xuất bản (FR-13, D-09, 0108): documents.share_mode
--   (private | internal | public, mặc định internal) và bảng document_shares (17 bảng).
-- v0.9: danh mục tự động khi tải lên (D-10, 0109): documents.category_source
--   (user | auto | pending, mặc định user) và danh mục hệ thống CHUA-PHAN-LOAI "Chưa phân loại".
-- v0.12: D-11 - document_approvals.action thêm 'withdraw' (chủ sở hữu rút lại) và 'return' (trả lại
--   chủ sở hữu) (0110, chỉ đổi ràng buộc CHECK).
-- v0.13 (bổ sung sau demo 09/11):
--   D-12 (0111): storage_locations.is_virtual + dòng hệ thống KHO-CHUNG; documents.has_physical_copy.
--   FR-14 (0112): bảng system_settings (thời gian lưu thùng rác, audit log).
--   FR-17 (0113): bảng daily_activity_stats + index audit_logs(action, created_at).
--   FR-15 (0114): bảng document_attachments (tài liệu đi kèm).
--   FR-18 (0115): bảng share_links (chia sẻ ra ngoài bằng link + OTP); processing_jobs.kind thêm EMAIL. (21 bảng)
-- v0.14: FR-19 hiệu lực tài liệu (0116): documents.validity_status (unspecified | effective |
--   effective_until | expired, mặc định unspecified), valid_until, validity_updated_by, validity_updated_at,
--   validity_reminded_on + index ix_documents_validity. FR-20 không đổi bảng.
-- v0.15: không đổi cấu trúc (vẫn 21 bảng); chỉ đổi quy tắc lưu dữ liệu ở tầng ứng dụng (job đã kết thúc
--   giữ 30 ngày; nhật ký của tài liệu bị xóa vĩnh viễn được xóa cùng tài liệu).
-- v0.16: P2-07 (0117, chỉ dữ liệu): yêu cầu mượn 'pending' của tài liệu đã xóa mềm chuyển 'rejected' (D-17).
--   FR-21 (0118): bảng guide_documents - tài liệu hướng dẫn sử dụng do Admin tải lên (22 bảng).
-- v0.17: FR-01 (0119): users.failed_login_count, users.locked_reason (failed_logins | admin; tài khoản đang khóa
--   trước v0.17 ghi 'admin'); bảng password_reset_tokens - link quên mật khẩu (chỉ lưu băm SHA-256, 30 phút) (23 bảng).
-- v0.18-v0.19: không đổi cấu trúc; system_settings thêm khóa email.smtp (cấu hình SMTP, mật khẩu mã hóa) và
--   job_retention_days (lưu hàng đợi xử lý 7-365 ngày).
-- v0.21: FR-07 (0120): bảng trash_entries - nhật ký tài liệu đã xóa vĩnh viễn khỏi thùng rác (reason expired |
--   manual) (24 bảng); system_settings thêm trash_log_retention_days. (0121): trigger audit append-only cho phép
--   DELETE khi phiên bật cờ app.audit_purge (chỉ tác vụ dọn nhật ký/xóa vĩnh viễn của hệ thống bật cờ).
-- v0.22-v0.25 (vẫn 24 bảng, chỉ thêm cột cho phép NULL):
--   P2-07 (0122): borrow_requests.reject_reason - lý do từ chối yêu cầu mượn (bắt buộc khi từ chối).
--   D-21 (0123): documents.file_sha256 + index - mã băm file gốc để cảnh báo tài liệu trùng (file cũ do tác vụ
--   nền tính dần); borrow_requests.decided_at, returned_at, returned_by (FK users, ON DELETE SET NULL) - mốc thời
--   gian phiếu mượn, lấy lại từ audit_logs; chuẩn hóa khoảng trắng trong documents.title.
--   D-22 (0124): notifications.document_id + index (không khóa ngoại) - tài liệu bị xóa thì thông báo của nó bị
--   xóa theo; lấy từ link_url /documents/{id}, xóa thông báo của tài liệu đã xóa. system_settings thêm khóa
--   notification_retention_days (lưu thông báo đã đọc 7-365 ngày, mặc định 90; chỉ dữ liệu).
-- v1.0.0 (phát hành 25/12/2026, vẫn 24 bảng):
--   P2-07 (0125): borrow_requests.storage_location VARCHAR(220) - nhãn "mã - tên" vị trí kho lúc duyệt mượn, để đổi
--   kho sau đó không làm sai lịch sử các lượt cũ; lượt cũ dựng lại từ audit_logs (set_storage_location).
-- v1.0.1 (phát hành 26/12/2026, không đổi cấu trúc):
--   BUG-20 (0126, chỉ dữ liệu): xóa thông báo yêu cầu mượn mới / gửi duyệt / rút lại đã gửi nhầm cho người không phải
--   Admin và không cùng phòng ban với tài liệu (tạo trước v1.0.0).
-- Toàn bộ chạy trong một transaction (BEGIN … COMMIT).
-- =====================================================================
BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE departments (
    id SERIAL NOT NULL, 
    name VARCHAR(150) NOT NULL, 
    code VARCHAR(50) NOT NULL, 
    description TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (code)
);

CREATE TABLE roles (
    id SERIAL NOT NULL, 
    name VARCHAR(50) NOT NULL, 
    description VARCHAR(255), 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (name)
);

CREATE TABLE categories (
    id SERIAL NOT NULL, 
    name VARCHAR(150) NOT NULL, 
    code VARCHAR(50) NOT NULL, 
    parent_id INTEGER, 
    retention_period_years INTEGER, 
    description TEXT, 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (code), 
    FOREIGN KEY(parent_id) REFERENCES categories (id) ON DELETE CASCADE
);

CREATE TABLE users (
    id UUID NOT NULL, 
    department_id INTEGER, 
    username VARCHAR(50) NOT NULL, 
    email VARCHAR(100) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    full_name VARCHAR(100) NOT NULL, 
    phone VARCHAR(20), 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    last_login_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL, 
    UNIQUE (username), 
    UNIQUE (email)
);

CREATE INDEX ix_users_department_id ON users (department_id);

CREATE TABLE user_roles (
    user_id UUID NOT NULL, 
    role_id INTEGER NOT NULL, 
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (user_id, role_id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE
);

CREATE TABLE documents (
    id UUID NOT NULL, 
    category_id INTEGER NOT NULL, 
    owner_id UUID, 
    department_id INTEGER, 
    title VARCHAR(255) NOT NULL, 
    document_code VARCHAR(100), 
    file_name VARCHAR(255) NOT NULL, 
    storage_key VARCHAR(500) NOT NULL, 
    mime_type VARCHAR(100) NOT NULL, 
    bytes BIGINT NOT NULL, 
    lifecycle_status VARCHAR(30) DEFAULT 'active' NOT NULL, 
    approval_status VARCHAR(30) DEFAULT 'draft' NOT NULL, 
    is_handwritten BOOLEAN DEFAULT false NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE RESTRICT, 
    FOREIGN KEY(owner_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL, 
    CONSTRAINT ck_documents_lifecycle_status CHECK (lifecycle_status IN ('active', 'deleted')), 
    CONSTRAINT ck_documents_approval_status CHECK (approval_status IN ('draft', 'pending_review', 'approved', 'rejected', 'published', 'unpublished'))
);

CREATE INDEX ix_documents_lifecycle_status ON documents (lifecycle_status);

CREATE INDEX ix_documents_created_at ON documents (created_at);

CREATE INDEX ix_documents_owner_id ON documents (owner_id);

CREATE INDEX ix_documents_category_id ON documents (category_id);

CREATE INDEX ix_documents_department_id ON documents (department_id);

CREATE TABLE document_pages (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    page_number INTEGER NOT NULL, 
    image_key VARCHAR(500) NOT NULL, 
    width INTEGER NOT NULL, 
    height INTEGER NOT NULL, 
    ocr_status VARCHAR(30) DEFAULT 'pending' NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_document_page UNIQUE (document_id, page_number), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
    CONSTRAINT ck_document_pages_ocr_status CHECK (ocr_status IN ('pending', 'completed', 'failed', 'needs_review'))
);

CREATE INDEX ix_document_pages_document_id ON document_pages (document_id);

CREATE TABLE processing_jobs (
    id UUID NOT NULL, 
    document_id UUID, 
    page_id UUID, 
    kind VARCHAR(30) NOT NULL, 
    queue_name VARCHAR(50) DEFAULT 'default' NOT NULL, 
    status VARCHAR(30) DEFAULT 'queued' NOT NULL, 
    schema_version INTEGER DEFAULT '1' NOT NULL, 
    idempotency_key VARCHAR(200) NOT NULL, 
    progress INTEGER DEFAULT '0' NOT NULL, 
    priority INTEGER DEFAULT '0' NOT NULL, 
    attempt INTEGER DEFAULT '0' NOT NULL, 
    max_attempts INTEGER DEFAULT '3' NOT NULL, 
    worker_id VARCHAR(100), 
    payload JSONB, 
    result JSONB, 
    error_code VARCHAR(50), 
    error_detail TEXT, 
    queued_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    started_at TIMESTAMP WITH TIME ZONE, 
    finished_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    CONSTRAINT chk_job_attempt CHECK (attempt <= max_attempts), 
    CONSTRAINT chk_job_progress CHECK (progress BETWEEN 0 AND 100), 
    CONSTRAINT ck_jobs_kind CHECK (kind IN ('OCR')), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(page_id) REFERENCES document_pages (id) ON DELETE CASCADE, 
    CONSTRAINT ck_jobs_status CHECK (status IN ('queued', 'processing', 'completed', 'failed')), 
    UNIQUE (idempotency_key)
);

CREATE INDEX ix_processing_jobs_document_id ON processing_jobs (document_id);

CREATE INDEX idx_jobs_kind_status ON processing_jobs (kind, status);

CREATE TABLE ocr_results (
    id UUID NOT NULL, 
    page_id UUID NOT NULL, 
    job_id UUID, 
    raw_text TEXT NOT NULL, 
    boxes JSONB, 
    confidence NUMERIC(5, 2), 
    engine_version VARCHAR(50) NOT NULL, 
    search_vector TSVECTOR, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_ocr_results_page_job UNIQUE (page_id, job_id), 
    FOREIGN KEY(page_id) REFERENCES document_pages (id) ON DELETE CASCADE, 
    FOREIGN KEY(job_id) REFERENCES processing_jobs (id) ON DELETE SET NULL
);

CREATE INDEX ix_ocr_results_page_id ON ocr_results (page_id);

CREATE INDEX idx_ocr_results_search_vector ON ocr_results USING gin (search_vector);

CREATE TABLE ocr_corrections (
    id UUID NOT NULL, 
    page_id UUID NOT NULL, 
    edited_by UUID, 
    version INTEGER NOT NULL, 
    corrected_text TEXT NOT NULL, 
    base_version INTEGER NOT NULL, 
    edited_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_ocr_corrections_page_version UNIQUE (page_id, version), 
    FOREIGN KEY(page_id) REFERENCES document_pages (id) ON DELETE CASCADE, 
    FOREIGN KEY(edited_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_ocr_corrections_page_id ON ocr_corrections (page_id);

CREATE TABLE audit_logs (
    id BIGSERIAL NOT NULL, 
    user_id UUID, 
    document_id UUID, 
    action VARCHAR(100) NOT NULL, 
    module VARCHAR(50) NOT NULL, 
    entity_type VARCHAR(50), 
    entity_id VARCHAR(100), 
    result VARCHAR(30) NOT NULL, 
    ip_address VARCHAR(45), 
    user_agent TEXT, 
    request_id VARCHAR(64), 
    state_before JSONB, 
    state_after JSONB, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE SET NULL, 
    CONSTRAINT ck_audit_logs_result CHECK (result IN ('success', 'failure'))
);

CREATE INDEX ix_audit_logs_document_id ON audit_logs (document_id);

CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);

CREATE INDEX idx_audit_logs_created_at ON audit_logs (created_at);

CREATE OR REPLACE FUNCTION fn_audit_logs_append_only() RETURNS trigger AS $$
BEGIN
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

CREATE TRIGGER trg_audit_logs_append_only
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION fn_audit_logs_append_only();;

INSERT INTO roles (name, description) VALUES ('ADMIN', 'Quản trị viên hệ thống');

INSERT INTO roles (name, description) VALUES ('OFFICER', 'Nhân viên nghiệp vụ');

INSERT INTO roles (name, description) VALUES ('APPROVER', 'Kiểm duyệt viên');

INSERT INTO departments (name, code, description) VALUES ('Phòng Hành chính - Tổng hợp', 'HC-TH', 'Đơn vị mặc định');

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0101

CREATE TABLE document_approvals (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    approver_id UUID, 
    action VARCHAR(20) NOT NULL, 
    comments TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_document_approvals_action CHECK (action IN ('submit', 'approve', 'reject', 'publish', 'unpublish')), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(approver_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_document_approvals_document_id ON document_approvals (document_id);

UPDATE alembic_version SET version_num='0101' WHERE alembic_version.version_num = '0001';

-- Running upgrade 0101 -> 0102

CREATE TABLE notifications (
    id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    title VARCHAR(255) NOT NULL, 
    type VARCHAR(50) NOT NULL, 
    is_read BOOLEAN DEFAULT false NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_user_read ON notifications (user_id, is_read);

UPDATE alembic_version SET version_num='0102' WHERE alembic_version.version_num = '0101';

-- Running upgrade 0102 -> 0103

CREATE TABLE document_extracted_fields (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    field_name VARCHAR(100) NOT NULL, 
    field_value TEXT, 
    extracted_method VARCHAR(30) NOT NULL, 
    is_verified BOOLEAN DEFAULT false NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_extracted_fields_document_field UNIQUE (document_id, field_name), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE
);

CREATE INDEX ix_document_extracted_fields_document_id ON document_extracted_fields (document_id);

UPDATE alembic_version SET version_num='0103' WHERE alembic_version.version_num = '0102';

-- Running upgrade 0103 -> 0104

CREATE TABLE storage_locations (
    id SERIAL NOT NULL, 
    name VARCHAR(150) NOT NULL, 
    code VARCHAR(50) NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (code)
);

CREATE TABLE borrow_requests (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    requester_id UUID, 
    approver_id UUID, 
    status VARCHAR(20) DEFAULT 'pending' NOT NULL, 
    from_date DATE NOT NULL, 
    to_date DATE NOT NULL, 
    purpose TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_borrow_requests_status CHECK (status IN ('pending', 'approved', 'rejected', 'returned')), 
    CONSTRAINT ck_borrow_requests_dates CHECK (from_date <= to_date), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(requester_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(approver_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_borrow_requests_requester_id ON borrow_requests (requester_id);

CREATE INDEX ix_borrow_requests_document_status ON borrow_requests (document_id, status);

ALTER TABLE documents ADD COLUMN storage_location_id INTEGER;

ALTER TABLE documents ADD CONSTRAINT fk_documents_storage_location_id FOREIGN KEY(storage_location_id) REFERENCES storage_locations (id) ON DELETE SET NULL;

CREATE INDEX ix_documents_storage_location_id ON documents (storage_location_id);

UPDATE alembic_version SET version_num='0104' WHERE alembic_version.version_num = '0103';

-- Running upgrade 0104 -> 0105

ALTER TABLE processing_jobs DROP CONSTRAINT ck_jobs_kind;

ALTER TABLE processing_jobs ADD CONSTRAINT ck_jobs_kind CHECK (kind IN ('OCR', 'EXTRACT', 'CLASSIFY', 'BULK_IMPORT'));

UPDATE alembic_version SET version_num='0105' WHERE alembic_version.version_num = '0104';

-- Running upgrade 0105 -> 0106

ALTER TABLE notifications ADD COLUMN message TEXT;

ALTER TABLE notifications ADD COLUMN link_url VARCHAR(500);

UPDATE alembic_version SET version_num='0106' WHERE alembic_version.version_num = '0105';

-- Running upgrade 0106 -> 0107

INSERT INTO roles (name, description) SELECT 'VIEWER', 'Người dùng thông thường' WHERE NOT EXISTS (SELECT 1 FROM roles WHERE name = 'VIEWER');

UPDATE alembic_version SET version_num='0107' WHERE alembic_version.version_num = '0106';

-- Running upgrade 0107 -> 0108

ALTER TABLE documents ADD COLUMN share_mode VARCHAR(30) DEFAULT 'internal' NOT NULL;

ALTER TABLE documents ADD CONSTRAINT ck_documents_share_mode CHECK (share_mode IN ('private', 'internal', 'public'));

CREATE TABLE document_shares (
    id BIGSERIAL NOT NULL, 
    document_id UUID NOT NULL, 
    department_id INTEGER, 
    user_id UUID, 
    created_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_document_shares_target CHECK ((department_id IS NULL) <> (user_id IS NULL)), 
    CONSTRAINT uq_document_shares_department UNIQUE (document_id, department_id), 
    CONSTRAINT uq_document_shares_user UNIQUE (document_id, user_id), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_document_shares_document_id ON document_shares (document_id);

CREATE INDEX ix_document_shares_department_id ON document_shares (department_id);

CREATE INDEX ix_document_shares_user_id ON document_shares (user_id);

UPDATE alembic_version SET version_num='0108' WHERE alembic_version.version_num = '0107';

-- Running upgrade 0108 -> 0109

ALTER TABLE documents ADD COLUMN category_source VARCHAR(30) DEFAULT 'user' NOT NULL;

ALTER TABLE documents ADD CONSTRAINT ck_documents_category_source CHECK (category_source IN ('user', 'auto', 'pending'));

INSERT INTO categories (name, code, description, is_active) SELECT 'Chưa phân loại', 'CHUA-PHAN-LOAI', 'Danh mục hệ thống: tài liệu chờ tự phân loại sau OCR (D-10)', true WHERE NOT EXISTS (SELECT 1 FROM categories WHERE code = 'CHUA-PHAN-LOAI');

UPDATE alembic_version SET version_num='0109' WHERE alembic_version.version_num = '0108';

-- Running upgrade 0109 -> 0110

ALTER TABLE document_approvals DROP CONSTRAINT ck_document_approvals_action;

ALTER TABLE document_approvals ADD CONSTRAINT ck_document_approvals_action CHECK (action IN ('submit', 'approve', 'reject', 'publish', 'unpublish', 'withdraw', 'return'));

UPDATE alembic_version SET version_num='0110' WHERE alembic_version.version_num = '0109';

-- Running upgrade 0110 -> 0111

ALTER TABLE storage_locations ADD COLUMN is_virtual BOOLEAN DEFAULT false NOT NULL;

ALTER TABLE documents ADD COLUMN has_physical_copy BOOLEAN;

INSERT INTO storage_locations (name, code, is_virtual) VALUES ('Kho chung (không có bản cứng)', 'KHO-CHUNG', true);

UPDATE documents SET has_physical_copy = true WHERE storage_location_id IS NOT NULL;

UPDATE alembic_version SET version_num='0111' WHERE alembic_version.version_num = '0110';

-- Running upgrade 0111 -> 0112

CREATE TABLE system_settings (
    key VARCHAR(100) NOT NULL, 
    value JSONB NOT NULL, 
    updated_by UUID, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (key), 
    FOREIGN KEY(updated_by) REFERENCES users (id) ON DELETE SET NULL
);

UPDATE alembic_version SET version_num='0112' WHERE alembic_version.version_num = '0111';

-- Running upgrade 0112 -> 0113

CREATE TABLE daily_activity_stats (
    day DATE NOT NULL, 
    user_id UUID NOT NULL, 
    metric VARCHAR(50) NOT NULL, 
    department_id INTEGER, 
    value FLOAT NOT NULL, 
    PRIMARY KEY (day, user_id, metric), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL
);

CREATE INDEX ix_daily_activity_stats_department_id ON daily_activity_stats (department_id);

CREATE INDEX idx_audit_logs_action_created_at ON audit_logs (action, created_at);

UPDATE alembic_version SET version_num='0113' WHERE alembic_version.version_num = '0112';

-- Running upgrade 0113 -> 0114

CREATE TABLE document_attachments (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    file_name VARCHAR(255) NOT NULL, 
    storage_key VARCHAR(500) NOT NULL, 
    mime_type VARCHAR(100) NOT NULL, 
    bytes BIGINT NOT NULL, 
    uploaded_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(uploaded_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_document_attachments_document_id ON document_attachments (document_id);

UPDATE alembic_version SET version_num='0114' WHERE alembic_version.version_num = '0113';

-- Running upgrade 0114 -> 0115

CREATE TABLE share_links (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    token_hash VARCHAR(64) NOT NULL, 
    recipient_email VARCHAR(255) NOT NULL, 
    allow_download BOOLEAN NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    revoked_at TIMESTAMP WITH TIME ZONE, 
    email_status VARCHAR(20) NOT NULL, 
    created_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    last_accessed_at TIMESTAMP WITH TIME ZONE, 
    access_count INTEGER NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
    UNIQUE (token_hash), 
    FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_share_links_document_id ON share_links (document_id);

ALTER TABLE processing_jobs DROP CONSTRAINT ck_jobs_kind;

ALTER TABLE processing_jobs ADD CONSTRAINT ck_jobs_kind CHECK (kind IN ('OCR', 'EXTRACT', 'CLASSIFY', 'BULK_IMPORT', 'EMAIL'));

UPDATE alembic_version SET version_num='0115' WHERE alembic_version.version_num = '0114';

-- Running upgrade 0115 -> 0116

ALTER TABLE documents ADD COLUMN validity_status VARCHAR(30) DEFAULT 'unspecified' NOT NULL;

ALTER TABLE documents ADD CONSTRAINT ck_documents_validity_status CHECK (validity_status IN ('unspecified', 'effective', 'effective_until', 'expired'));

ALTER TABLE documents ADD COLUMN valid_until DATE;

ALTER TABLE documents ADD COLUMN validity_updated_by UUID;

ALTER TABLE documents ADD COLUMN validity_updated_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE documents ADD COLUMN validity_reminded_on DATE;

ALTER TABLE documents ADD CONSTRAINT fk_documents_validity_updated_by FOREIGN KEY(validity_updated_by) REFERENCES users (id) ON DELETE SET NULL;

CREATE INDEX ix_documents_validity ON documents (validity_status, valid_until);

UPDATE alembic_version SET version_num='0116' WHERE alembic_version.version_num = '0115';

-- Running upgrade 0116 -> 0117

UPDATE borrow_requests SET status = 'rejected' WHERE status = 'pending' AND document_id IN (SELECT id FROM documents WHERE lifecycle_status = 'deleted');

UPDATE alembic_version SET version_num='0117' WHERE alembic_version.version_num = '0116';

-- Running upgrade 0117 -> 0118

CREATE TABLE guide_documents (
    id UUID NOT NULL, 
    title VARCHAR(255) NOT NULL, 
    description TEXT, 
    file_name VARCHAR(255) NOT NULL, 
    storage_key VARCHAR(500) NOT NULL, 
    mime_type VARCHAR(150) NOT NULL, 
    bytes BIGINT NOT NULL, 
    uploaded_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(uploaded_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_guide_documents_created_at ON guide_documents (created_at);

UPDATE alembic_version SET version_num='0118' WHERE alembic_version.version_num = '0117';

-- Running upgrade 0118 -> 0119

ALTER TABLE users ADD COLUMN failed_login_count INTEGER DEFAULT '0' NOT NULL;

ALTER TABLE users ADD COLUMN locked_reason VARCHAR(20);

UPDATE users SET locked_reason = 'admin' WHERE is_active = false;

CREATE TABLE password_reset_tokens (
    id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    token_hash VARCHAR(64) NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    used_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (token_hash)
);

CREATE INDEX ix_password_reset_tokens_user_id ON password_reset_tokens (user_id);

UPDATE alembic_version SET version_num='0119' WHERE alembic_version.version_num = '0118';

-- Running upgrade 0119 -> 0120

CREATE TABLE trash_entries (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    title VARCHAR(255) NOT NULL, 
    file_name VARCHAR(255) NOT NULL, 
    category_name VARCHAR(150), 
    owner_id UUID, 
    department_id INTEGER, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    restore_deadline TIMESTAMP WITH TIME ZONE, 
    purged_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    reason VARCHAR(20) NOT NULL, 
    purged_by UUID, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_trash_entries_reason CHECK (reason IN ('expired', 'manual')), 
    FOREIGN KEY(owner_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL, 
    FOREIGN KEY(purged_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_trash_entries_purged_at ON trash_entries (purged_at);

UPDATE alembic_version SET version_num='0120' WHERE alembic_version.version_num = '0119';

-- Running upgrade 0120 -> 0121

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
$$ LANGUAGE plpgsql;;

UPDATE alembic_version SET version_num='0121' WHERE alembic_version.version_num = '0120';

-- Running upgrade 0121 -> 0122

ALTER TABLE borrow_requests ADD COLUMN reject_reason TEXT;

UPDATE alembic_version SET version_num='0122' WHERE alembic_version.version_num = '0121';

-- Running upgrade 0122 -> 0123

ALTER TABLE documents ADD COLUMN file_sha256 VARCHAR(64);

CREATE INDEX ix_documents_file_sha256 ON documents (file_sha256);

ALTER TABLE borrow_requests ADD COLUMN decided_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE borrow_requests ADD COLUMN returned_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE borrow_requests ADD COLUMN returned_by UUID;

ALTER TABLE borrow_requests ADD CONSTRAINT fk_borrow_requests_returned_by FOREIGN KEY(returned_by) REFERENCES users (id) ON DELETE SET NULL;

-- Dữ liệu (tương đương _backfill_borrow_timeline): lấy lần duyệt/từ chối và lần xác nhận trả mới nhất trong audit_logs.
UPDATE borrow_requests b SET decided_at = a.created_at
FROM (SELECT DISTINCT ON (entity_id) entity_id, created_at FROM audit_logs
      WHERE entity_type = 'borrow_request' AND action IN ('borrow_approve', 'borrow_reject')
      ORDER BY entity_id, created_at DESC) a
WHERE b.id::text = lower(a.entity_id);

UPDATE borrow_requests b SET returned_at = a.created_at, returned_by = a.user_id
FROM (SELECT DISTINCT ON (entity_id) entity_id, created_at, user_id FROM audit_logs
      WHERE entity_type = 'borrow_request' AND action = 'borrow_return'
      ORDER BY entity_id, created_at DESC) a
WHERE b.id::text = lower(a.entity_id);

-- Dữ liệu (tương đương _clean_titles): gộp khoảng trắng liên tiếp trong tiêu đề, tối đa 255 ký tự.
UPDATE documents SET title = rtrim(left(btrim(regexp_replace(title, '\s+', ' ', 'g')), 255))
WHERE title IS DISTINCT FROM rtrim(left(btrim(regexp_replace(title, '\s+', ' ', 'g')), 255))
  AND rtrim(left(btrim(regexp_replace(title, '\s+', ' ', 'g')), 255)) <> '';

UPDATE alembic_version SET version_num='0123' WHERE alembic_version.version_num = '0122';

-- Running upgrade 0123 -> 0124

ALTER TABLE notifications ADD COLUMN document_id UUID;

CREATE INDEX ix_notifications_document_id ON notifications (document_id);

-- Dữ liệu (tương đương _backfill_and_clean): gắn tài liệu theo link_url /documents/{id}, rồi xóa thông báo của
-- tài liệu đang trong thùng rác hoặc đã xóa vĩnh viễn.
UPDATE notifications
SET document_id = substring(link_url FROM '^/documents/([0-9a-fA-F-]{36})')::uuid
WHERE link_url ~ '^/documents/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}([/?]|$)';

DELETE FROM notifications n
WHERE n.document_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM documents d WHERE d.id = n.document_id AND d.lifecycle_status <> 'deleted');

UPDATE alembic_version SET version_num='0124' WHERE alembic_version.version_num = '0123';

-- Running upgrade 0124 -> 0125

ALTER TABLE borrow_requests ADD COLUMN storage_location VARCHAR(220);

-- Dữ liệu (tương đương _backfill): lượt mượn đã quyết định (không còn chờ duyệt) lấy vị trí kho tại lúc duyệt/từ
-- chối (không có thì lúc tạo): vị trí sau lần đổi kho gần nhất trước thời điểm đó; chưa đổi lần nào trước đó thì vị
-- trí trước lần đổi đầu tiên; tài liệu chưa từng đổi kho thì vị trí hiện tại.
UPDATE borrow_requests br
SET storage_location = sl.code || ' - ' || sl.name
FROM (
    SELECT r.id,
           CASE
               WHEN EXISTS (SELECT 1 FROM audit_logs a
                            WHERE a.action = 'set_storage_location' AND a.document_id = r.document_id
                              AND a.created_at <= COALESCE(r.decided_at, r.created_at))
               THEN (SELECT (a.state_after ->> 'storage_location_id')::int FROM audit_logs a
                     WHERE a.action = 'set_storage_location' AND a.document_id = r.document_id
                       AND a.created_at <= COALESCE(r.decided_at, r.created_at)
                     ORDER BY a.created_at DESC LIMIT 1)
               WHEN EXISTS (SELECT 1 FROM audit_logs a
                            WHERE a.action = 'set_storage_location' AND a.document_id = r.document_id)
               THEN (SELECT (a.state_before ->> 'storage_location_id')::int FROM audit_logs a
                     WHERE a.action = 'set_storage_location' AND a.document_id = r.document_id
                     ORDER BY a.created_at ASC LIMIT 1)
               ELSE (SELECT d.storage_location_id FROM documents d WHERE d.id = r.document_id)
           END AS loc_id
    FROM borrow_requests r
    WHERE r.status <> 'pending'
) x
JOIN storage_locations sl ON sl.id = x.loc_id
WHERE br.id = x.id;

UPDATE alembic_version SET version_num='0125' WHERE alembic_version.version_num = '0124';

-- Running upgrade 0125 -> 0126

-- Dữ liệu (tương đương upgrade): thông báo cần duyệt gắn tài liệu, người nhận không phải Admin và tài liệu không
-- thuộc phòng ban nào hoặc khác phòng ban người nhận. Thông báo không gắn tài liệu được giữ.
DELETE FROM notifications n
USING documents d, users u
WHERE d.id = n.document_id
  AND u.id = n.user_id
  AND n.type IN ('borrow.created', 'approval.submit', 'approval.withdraw')
  AND NOT EXISTS (SELECT 1 FROM user_roles ur JOIN roles r ON r.id = ur.role_id
                  WHERE ur.user_id = u.id AND r.name = 'ADMIN')
  AND (d.department_id IS NULL OR u.department_id IS DISTINCT FROM d.department_id);

UPDATE alembic_version SET version_num='0126' WHERE alembic_version.version_num = '0125';

COMMIT;

