import { ChevronLeft, ChevronRight, CircleAlert, Inbox, X, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import { ApiError, errorMessage } from "@/shared/api/client";
import { PAGE_SIZES } from "@/shared/lib/pageSize";
import { APPROVAL_LABELS, JOB_STATUS_LABELS, pageStatusLabel } from "@/shared/lib/format";

import s from "./ui.module.css";

export function Spinner({ label = "Đang tải" }: { label?: string }) {
  return <span className={s.spinner} role="status" aria-label={label} />;
}

export function Loading() {
  return (
    <div className={s.center}>
      <Spinner />
    </div>
  );
}

/** BUG-25: thông báo mới xuất hiện ngoài vùng đang nhìn (vd. đầu trang khi nút bấm ở cuối form) thì cuộn tới. */
export function useRevealOnChange<T extends HTMLElement>(key: unknown) {
  const ref = useRef<T>(null);
  useEffect(() => {
    if (key) ref.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }, [key]);
  return ref;
}

export function ErrorBox({ error }: { error: unknown }) {
  const ref = useRevealOnChange<HTMLDivElement>(error);
  if (!error) return null;
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <div ref={ref} className={s.error} role="alert">
      <CircleAlert size={18} className={s.errorIcon} aria-hidden />
      <div>
        {errorMessage(error)}
        {requestId && <small>Mã tra cứu: {requestId}</small>}
      </div>
    </div>
  );
}

export function EmptyState({ children, icon: Icon = Inbox }: { children: ReactNode; icon?: LucideIcon }) {
  return (
    <div className={s.empty}>
      <span className={s.emptyIcon}>
        <Icon size={24} aria-hidden />
      </span>
      <div>{children}</div>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
  icon: Icon,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <div className={s.header}>
      <div className={s.titleRow}>
        {Icon && (
          <span className={s.titleIcon}>
            <Icon size={22} aria-hidden />
          </span>
        )}
        <div>
          <h1>{title}</h1>
          {subtitle && <p className="muted">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="row">{actions}</div>}
    </div>
  );
}

type Tone = "ok" | "warn" | "danger" | "info" | "neutral";

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`${s.badge} ${tone !== "neutral" ? s[tone] : ""}`}>{children}</span>;
}

const JOB_TONE: Record<string, Tone> = { queued: "info", processing: "info", completed: "ok", failed: "danger" };
const PAGE_TONE: Record<string, Tone> = { completed: "ok", needs_review: "warn", failed: "danger" };
const APPROVAL_TONE: Record<string, Tone> = {
  pending_review: "info",
  approved: "ok",
  published: "ok",
  rejected: "danger",
  unpublished: "warn",
};

/** errorCode = "CANCELLED": job người dùng đã dừng (status failed) -> nhãn trung tính "Đã dừng" thay vì "Lỗi". */
export function JobBadge({ status, errorCode }: { status: string | null | undefined; errorCode?: string | null }) {
  if (!status) return <span className="muted">—</span>;
  if (status === "failed" && errorCode === "CANCELLED") return <Badge>Đã dừng</Badge>;
  return <Badge tone={JOB_TONE[status] ?? "neutral"}>{JOB_STATUS_LABELS[status] ?? status}</Badge>;
}

export function PageStatusBadge({ status, textLayer = false }: { status: string; textLayer?: boolean }) {
  return <Badge tone={PAGE_TONE[status] ?? "neutral"}>{pageStatusLabel(status, textLayer)}</Badge>;
}

export function ApprovalBadge({ status }: { status: string }) {
  return <Badge tone={APPROVAL_TONE[status] ?? "neutral"}>{APPROVAL_LABELS[status] ?? status}</Badge>;
}

export function ProgressBar({ value }: { value: number }) {
  return (
    <div className={s.progress} role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
      <div className={s.progressBar} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
    </div>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onChange,
  onPageSizeChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
  /** v1.1.0: chọn số dòng mỗi trang; nơi gọi phải đưa danh sách về trang 1. */
  onPageSizeChange: (size: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className={s.pager}>
      <label className={s.pageSize}>
        Hiển thị
        <select
          className="select"
          aria-label="Số dòng mỗi trang"
          value={pageSize}
          onChange={(e) => onPageSizeChange(Number(e.target.value))}
        >
          {PAGE_SIZES.map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
        dòng/trang
      </label>
      <span className="muted">
        {total} kết quả · trang {page}/{pages}
      </span>
      <button className="btn btn-sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <ChevronLeft size={15} aria-hidden /> Trước
      </button>
      <button className="btn btn-sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Sau <ChevronRight size={15} aria-hidden />
      </button>
    </div>
  );
}

export function Field({
  label,
  hint,
  error,
  children,
  htmlFor,
}: {
  label: string;
  hint?: ReactNode;
  error?: string;
  children: ReactNode;
  htmlFor?: string;
}) {
  return (
    <div className={s.field}>
      <label htmlFor={htmlFor}>{label}</label>
      {children}
      {hint && <span className={s.hint}>{hint}</span>}
      {error && <span className={s.fieldError}>{error}</span>}
    </div>
  );
}

const DATA_INPUT = "input:not([type=checkbox]):not([type=radio]), textarea";

export function Modal({
  title,
  children,
  onClose,
  actions,
  aside,
  closeLabel = "Đóng",
  size = "md",
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  actions?: ReactNode;
  /** Nội dung bên trái thanh nút (vd. tóm tắt "ai có quyền"). */
  aside?: ReactNode;
  closeLabel?: string;
  size?: "md" | "lg";
}) {
  // BUG-53: đã nhập dữ liệu vào ô trong hộp thoại thì bấm ra ngoài / Esc hỏi lại trước khi đóng (nút X, Đóng/Hủy vẫn
  // đóng ngay vì là thao tác chủ ý)
  const [touched, setTouched] = useState(false);
  const [asking, setAsking] = useState(false);
  const requestClose = useCallback(() => (touched ? setAsking(true) : onClose()), [touched, onClose]);
  // Esc đóng hộp thoại (ngoài nút X và bấm ra ngoài)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (asking) setAsking(false);
      else requestClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [requestClose, asking]);
  return (
    <div className={s.backdrop} role="presentation" onMouseDown={(e) => e.target === e.currentTarget && requestClose()}>
      <div
        className={`${s.modal} ${size === "lg" ? s.modalLg : ""}`}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onInput={(e) => {
          const t = e.target as HTMLElement;
          // ô tìm kiếm / gợi ý (vd. tìm người để chia sẻ) không phải dữ liệu của biểu mẫu
          if (t.matches(DATA_INPUT) && !t.matches("[role=combobox], [type=search]")) setTouched(true);
        }}
      >
        <div className={s.modalHead}>
          <h2>{title}</h2>
          <button className="btn btn-ghost btn-sm btn-icon" onClick={onClose} aria-label="Đóng hộp thoại">
            <X size={18} aria-hidden />
          </button>
        </div>
        <div className={s.modalBody}>{children}</div>
        {asking ? (
          <div className={s.modalActions} role="alert">
            <span className={s.modalAside}>Bỏ dữ liệu đang nhập và đóng hộp thoại?</span>
            <button className="btn" onClick={() => setAsking(false)} autoFocus>
              Tiếp tục nhập
            </button>
            <button className="btn btn-danger" onClick={onClose}>
              Bỏ và đóng
            </button>
          </div>
        ) : (
          <div className={s.modalActions}>
            {aside && <div className={s.modalAside}>{aside}</div>}
            <button className="btn" onClick={onClose}>
              {closeLabel}
            </button>
            {actions}
          </div>
        )}
      </div>
    </div>
  );
}

export interface TabDef {
  id: string;
  label: string;
  render: () => ReactNode;
}

/** active + onChange: tab do trang điều khiển (vd. lưu trên URL); không truyền thì Tabs tự giữ trạng thái. */

/** BUG-35: hộp xác nhận cùng kiểu với giao diện (thay hộp confirm mặc định của trình duyệt). */
export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  danger = false,
  busy = false,
  error,
  onConfirm,
  onCancel,
}: {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  danger?: boolean;
  busy?: boolean;
  error?: unknown;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <Modal
      title={title}
      onClose={onCancel}
      closeLabel="Hủy"
      actions={
        <button
          className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
          disabled={busy}
          onClick={onConfirm}
          autoFocus
        >
          {confirmLabel}
        </button>
      }
    >
      <div className="stack">
        <ErrorBox error={error} />
        {children}
      </div>
    </Modal>
  );
}

export function Tabs({
  tabs,
  initial,
  active: controlled,
  onChange,
}: {
  tabs: TabDef[];
  initial?: string;
  active?: string;
  onChange?: (id: string) => void;
}) {
  const [own, setOwn] = useState(initial ?? tabs[0]?.id);
  const active = controlled ?? own;
  const setActive = (id: string) => {
    setOwn(id);
    onChange?.(id);
  };
  const current = tabs.find((t) => t.id === active) ?? tabs[0];
  if (!current) return null;
  return (
    <div>
      <div className={s.tabs} role="tablist">
        {tabs.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={t.id === current.id}
            className={`${s.tab} ${t.id === current.id ? s.tabActive : ""}`}
            onClick={() => setActive(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel">{current.render()}</div>
    </div>
  );
}

/** Lỗi theo trường từ envelope 422/409 ({fields}) để hiện dưới ô nhập. */
/** BUG-10: máy chủ trả mã lỗi ổn định theo trường (vd. "duplicate"); hiển thị câu tiếng Việt thay vì mã thô. */
const FIELD_CODE_MESSAGES: Record<string, string> = {
  required: "Không được để trống",
  empty: "Không được để trống",
  invalid: "Giá trị không hợp lệ",
  duplicate: "Đã tồn tại, hãy nhập giá trị khác",
  too_many: "Vượt quá số lượng cho phép",
  too_long: "Quá dài",
  too_large: "Quá lớn",
  out_of_range: "Ngoài phạm vi cho phép",
  range: "Ngoài phạm vi cho phép",
  range_too_long: "Khoảng thời gian quá dài",
  not_found: "Không tìm thấy",
  unavailable: "Không khả dụng",
  inactive: "Đã ngừng sử dụng",
  in_past: "Không được là ngày trong quá khứ",
  after_to: "Ngày bắt đầu phải trước ngày kết thúc",
  before_from: "Ngày kết thúc phải sau ngày bắt đầu",
  before_from_date: "Ngày kết thúc phải sau ngày bắt đầu",
  conflict: "Xung đột với dữ liệu hiện có",
  manifest_required: "Lô thiếu manifest.csv: tải file mẫu, khai báo các file cần nhập rồi chọn kèm manifest.csv",
  type: "Loại không được hỗ trợ",
};

export function fieldErrors(err: unknown): Record<string, string> {
  if (!(err instanceof ApiError) || !err.fields) return {};
  return Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, FIELD_CODE_MESSAGES[v] ?? v]));
}
