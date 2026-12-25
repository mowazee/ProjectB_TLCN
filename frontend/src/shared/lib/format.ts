/** Định dạng hiển thị (thời gian API là ISO 8601 UTC -> giờ địa phương). */

const pad2 = (n: number) => String(n).padStart(2, "0");

/** v0.23: dd/mm/yyyy cố định (không phụ thuộc kiểu ngắn của trình duyệt, vốn ra năm 2 chữ số). */
const dmy = (d: Date) => `${pad2(d.getDate())}/${pad2(d.getMonth() + 1)}/${d.getFullYear()}`;

/** "HH:mm dd/mm/yyyy" theo giờ máy người dùng. */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : `${pad2(d.getHours())}:${pad2(d.getMinutes())} ${dmy(d)}`;
}

/** "dd/mm/yyyy"; chuỗi yyyy-mm-dd là ngày (không đổi múi giờ). */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  return Number.isNaN(d.getTime()) ? iso : dmy(d);
}

/** v0.23: yyyy-mm-dd theo giờ máy (toISOString() là ngày UTC: trước 7 giờ sáng giờ VN bị lùi một ngày). */
export function localIsoDate(d: Date = new Date()): string {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

/** v0.23: nhãn kỳ thống kê: yyyy-mm-dd -> dd/mm/yyyy, yyyy-mm -> mm/yyyy, còn lại giữ nguyên. */
export function formatPeriod(p: string): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(p)) return formatDate(p);
  if (/^\d{4}-\d{2}$/.test(p)) return `${p.slice(5)}/${p.slice(0, 4)}`;
  return p;
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export const JOB_STATUS_LABELS: Record<string, string> = {
  queued: "Đang chờ",
  processing: "Đang xử lý",
  completed: "Hoàn tất",
  failed: "Lỗi",
};

export const PAGE_STATUS_LABELS: Record<string, string> = {
  pending: "Chưa xử lý",
  completed: "Đã OCR",
  failed: "Lỗi",
  needs_review: "Cần xem lại",
};

/** BUG-44: nguồn văn bản của trang theo tên dễ hiểu (tên/phiên bản engine kỹ thuật chỉ hiện khi rê chuột). */
export function engineLabel(engine: string | null | undefined, textLayer = false): string {
  const e = (engine ?? "").toLowerCase();
  if (textLayer || e.startsWith("pymupdf")) return "Lớp chữ có sẵn trong PDF (không cần OCR)";
  if (!e) return "—";
  if (/hw|handwrit|transformer/.test(e)) return "OCR chữ viết tay";
  return "OCR chữ in";
}

/** BUG-45: trang lấy chữ từ lớp chữ PDF thì không ghi "Đã OCR". */
export function pageStatusLabel(status: string, textLayer = false): string {
  if (status === "completed" && textLayer) return "Đã lấy chữ từ PDF";
  return PAGE_STATUS_LABELS[status] ?? status;
}

export const APPROVAL_LABELS: Record<string, string> = {
  draft: "Nháp",
  pending_review: "Chờ duyệt",
  approved: "Đã duyệt",
  rejected: "Bị từ chối",
  published: "Đã xuất bản",
  unpublished: "Đã hủy xuất bản",
};

export const ROLE_LABELS: Record<string, string> = {
  ADMIN: "Quản trị viên",
  OFFICER: "Nghiệp vụ",
  APPROVER: "Kiểm duyệt",
  VIEWER: "Người dùng thông thường",
};

/** Confidence là điểm model tự đánh giá, không phải độ chính xác (NFR-08). */
export function formatConfidence(v: number | string | null | undefined): string {
  if (v === null || v === undefined || v === "") return "—";
  return `${Number(v).toFixed(1)}`;
}

/** Chữ cái đầu của hai từ cuối (tên người Việt: "Nguyễn Văn An" -> "VA") cho avatar. */
export function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(-2)
    .map((w) => w[0] ?? "")
    .join("")
    .toUpperCase();
}
