import { APPROVAL_LABELS, ROLE_LABELS, formatDateTime } from "@/shared/lib/format";
import { VALIDITY_LABELS, formatDay } from "@/shared/lib/validity";

/** BUG-62: tên tiếng Việt của các trường hay gặp trong state_before / state_after của nhật ký. */
const FIELD_LABELS: Record<string, string> = {
  title: "Tiêu đề",
  document_code: "Số, ký hiệu",
  category_id: "Danh mục (mã)",
  category: "Danh mục",
  category_source: "Nguồn danh mục",
  department_id: "Phòng ban (mã)",
  department_name: "Phòng ban",
  owner_id: "Người sở hữu (mã)",
  lifecycle_status: "Trạng thái lưu trữ",
  approval_status: "Trạng thái duyệt",
  validity_status: "Hiệu lực",
  valid_until: "Hiệu lực đến",
  reason: "Lý do",
  comments: "Ghi chú",
  share_mode: "Chế độ chia sẻ",
  department_ids: "Phòng ban được chia sẻ (mã)",
  user_ids: "Người được chia sẻ (mã)",
  storage_location_id: "Vị trí kho (mã)",
  has_physical_copy: "Có bản cứng",
  status: "Trạng thái",
  from_date: "Từ ngày",
  to_date: "Đến ngày",
  approver_id: "Người duyệt (mã)",
  reject_reason: "Lý do từ chối",
  file_name: "Tên file",
  bytes: "Dung lượng (byte)",
  attachments: "Tài liệu đi kèm",
  attachment_id: "Tài liệu đi kèm (mã)",
  page_number: "Trang",
  version: "Phiên bản",
  base_version: "Phiên bản gốc",
  field_name: "Trường",
  field_value: "Giá trị",
  value: "Giá trị",
  is_verified: "Đã xác nhận",
  extracted_method: "Cách trích xuất",
  username: "Tên đăng nhập",
  full_name: "Họ tên",
  email: "Email",
  phone: "Số điện thoại",
  roles: "Vai trò",
  is_active: "Đang hoạt động",
  name: "Tên",
  code: "Mã",
  description: "Mô tả",
  parent_id: "Danh mục cha (mã)",
  active: "Đang dùng",
  label: "Nhãn",
  expires_at: "Hết hạn lúc",
  allow_download: "Cho tải về",
  recipient_email: "Email người nhận",
  batch_id: "Mã lô",
  via: "Thực hiện qua",
  rollback_of: "Hoàn tác bản ghi",
  password_changed: "Đổi mật khẩu",
  password_reset: "Đặt lại mật khẩu",
  revoked_sessions: "Phiên bị thu hồi",
};

const VALUE_LABELS: Record<string, Record<string, string>> = {
  approval_status: APPROVAL_LABELS,
  validity_status: VALIDITY_LABELS,
  lifecycle_status: { active: "Đang dùng", deleted: "Trong thùng rác" },
  share_mode: { private: "Riêng tư", internal: "Nội bộ", public: "Toàn hệ thống" },
  status: {
    pending: "Chờ duyệt",
    approved: "Đã duyệt / Đang mượn",
    rejected: "Từ chối",
    returned: "Đã trả",
  },
  category_source: { user: "Người dùng chọn", auto: "Tự phân loại", pending: "Chưa phân loại" },
  via: { extracted_field: "Xác nhận trường trích xuất" },
};

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const ISO_DATETIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/;

function formatValue(key: string, v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "boolean") return v ? "Có" : "Không";
  if (key === "roles" && Array.isArray(v)) return v.map((r) => ROLE_LABELS[String(r)] ?? String(r)).join(", ");
  if (Array.isArray(v)) {
    if (v.every((x) => typeof x !== "object" || x === null)) return v.length ? v.join(", ") : "(trống)";
    return v
      .map((x) => (x && typeof x === "object" && "file_name" in x ? String(x.file_name) : JSON.stringify(x)))
      .join(", ");
  }
  if (typeof v === "object") return JSON.stringify(v);
  const s = String(v);
  if (key === "extracted_method") return s === "manual" ? "Nhập tay" : "Tự động";
  const mapped = VALUE_LABELS[key]?.[s];
  if (mapped) return mapped;
  if (ISO_DATETIME.test(s)) return formatDateTime(s);
  if (ISO_DATE.test(s)) return formatDay(s);
  return s;
}

type State = Record<string, unknown> | null | undefined;

/** BUG-62, BUG-63: bảng Trước / Sau theo từng trường với tên tiếng Việt (thay JSON thô); chữ dài tự xuống dòng. */
export function AuditDetail({ before, after }: { before: State; after: State }) {
  const b = before ?? {};
  const a = after ?? {};
  const keys = [...new Set([...Object.keys(b), ...Object.keys(a)])];
  if (keys.length === 0) return <p className="muted">Bản ghi này không có dữ liệu chi tiết.</p>;
  const changed = (k: string) => JSON.stringify(b[k]) !== JSON.stringify(a[k]);
  const showBefore = before != null;
  const showAfter = after != null;
  return (
    <table className="table" style={{ tableLayout: "fixed", width: "100%" }} aria-label="Chi tiết thay đổi">
      <colgroup>
        <col style={{ width: "26%" }} />
        {showBefore && <col />}
        {showAfter && <col />}
      </colgroup>
      <thead>
        <tr>
          <th>Trường</th>
          {showBefore && <th>Trước</th>}
          {showAfter && <th>Sau</th>}
        </tr>
      </thead>
      <tbody>
        {keys.map((k) => {
          const diff = showBefore && showAfter && changed(k);
          return (
            <tr key={k} style={diff ? { background: "var(--c-warn-soft)" } : undefined}>
              <td className="break-any" title={k}>
                {FIELD_LABELS[k] ?? k}
              </td>
              {showBefore && <td className="break-any">{formatValue(k, b[k])}</td>}
              {showAfter && (
                <td className="break-any" style={diff ? { fontWeight: 600 } : undefined}>
                  {formatValue(k, a[k])}
                </td>
              )}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
