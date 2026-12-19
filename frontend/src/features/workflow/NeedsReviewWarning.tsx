import { TriangleAlert } from "lucide-react";
import { DocTitle } from "@/shared/components/DocTitle";

/** v0.21.3: cảnh báo trước khi gửi duyệt / duyệt / xuất bản tài liệu có trang OCR "Cần xem lại". Người dùng phải tích
 *  xác nhận mới bấm được Xác nhận; Đóng/Kiểm tra lại để hủy thao tác. */
export function NeedsReviewWarning({
  items,
  actionLabel,
  checked,
  onChange,
}: {
  /** tài liệu có trang cần xem lại: tiêu đề (null khi chỉ một tài liệu đang mở) + số trang */
  items: { title: string | null; pages: number }[];
  actionLabel: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  if (!items.length) return null;
  const single = items.length === 1 && items[0].title === null;
  return (
    <div
      role="alert"
      className="stack"
      style={{
        gap: 6,
        padding: "10px 12px",
        borderRadius: 8,
        background: "var(--c-warn-soft)",
        borderLeft: "3px solid var(--c-warn)",
      }}
    >
      <strong className="row" style={{ color: "var(--c-warn)" }}>
        <TriangleAlert size={18} aria-hidden />
        {single ? `Tài liệu có ${items[0].pages} trang cần xem lại` : `${items.length} tài liệu có trang cần xem lại`}
      </strong>
      {!single && (
        <ul style={{ margin: 0 }}>
          {items.map((it, i) => (
            <li key={i}>
              <DocTitle title={it.title} />: {it.pages} trang
            </li>
          ))}
        </ul>
      )}
      <span className="muted">
        Nội dung OCR của các trang này có thể chưa chính xác (điểm tin cậy thấp hoặc có ký tự lạ). Nên mở tài liệu kiểm
        tra, sửa trước khi tiếp tục.
      </span>
      <label className="row">
        <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
        Tôi đã biết, vẫn {actionLabel.toLowerCase()}
      </label>
    </div>
  );
}
