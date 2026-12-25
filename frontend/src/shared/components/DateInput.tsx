import { CalendarDays } from "lucide-react";
import { useRef, useState } from "react";

/** yyyy-mm-dd -> dd/mm/yyyy ("" giữ nguyên). */
export function isoToDmy(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : "";
}

/** dd/mm/yyyy (đủ 8 chữ số) -> yyyy-mm-dd nếu là ngày có thật, ngược lại null. */
export function dmyToIso(text: string): string | null {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text);
  if (!m) return null;
  const [d, mo, y] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const date = new Date(y, mo - 1, d);
  if (date.getFullYear() !== y || date.getMonth() !== mo - 1 || date.getDate() !== d) return null;
  return `${m[3]}-${m[2]}-${m[1]}`;
}

/** Chỉ giữ chữ số (tối đa 8) và tự chèn "/" sau ngày, tháng: "2012" -> "20/12". */
export function maskDmy(raw: string): string {
  const digits = raw.replace(/\D/g, "").slice(0, 8);
  if (digits.length <= 2) return digits;
  if (digits.length <= 4) return `${digits.slice(0, 2)}/${digits.slice(2)}`;
  return `${digits.slice(0, 2)}/${digits.slice(2, 4)}/${digits.slice(4)}`;
}

interface Props {
  /** yyyy-mm-dd hoặc "" */
  value: string;
  onChange: (iso: string) => void;
  id?: string;
  "aria-label"?: string;
  min?: string;
  max?: string;
  required?: boolean;
  className?: string;
}

/** v0.24: ô chọn ngày hiển thị và gõ theo dd/mm/yyyy ở mọi trình duyệt (ô date gốc hiện theo ngôn ngữ trình duyệt,
 *  vd. mm/dd/yyyy khi trình duyệt tiếng Anh). Nút lịch mở bộ chọn ngày gốc; giá trị trao đổi vẫn là yyyy-mm-dd.
 *  Chỉ báo ra ngoài khi gõ đủ một ngày có thật (hoặc xóa trống). BUG-19: gõ ngày không có thật (vd. 31/02/2026) hoặc
 *  gõ dở rồi rời ô thì giữ nguyên chữ đã gõ và báo "Ngày không hợp lệ" ngay dưới ô (trước đây lặng lẽ trả về ngày cũ). */
export function DateInput({ value, onChange, id, "aria-label": ariaLabel, min, max, required, className }: Props) {
  const [draft, setDraft] = useState(isoToDmy(value));
  const [shown, setShown] = useState(value);
  const [left, setLeft] = useState(false); // đã rời ô với nội dung gõ dở
  const picker = useRef<HTMLInputElement>(null);
  if (value !== shown) {
    // giá trị đổi từ ngoài (chọn trên lịch, nút đặt lại...): cập nhật ô chữ
    setShown(value);
    setDraft(isoToDmy(value));
  }
  const iso = dmyToIso(draft);
  const invalid = !!draft && !iso && (draft.length === 10 || left);

  const type = (raw: string) => {
    const next = maskDmy(raw);
    setLeft(false);
    setDraft(next);
    if (!next) onChange("");
    else {
      const parsed = dmyToIso(next);
      if (parsed && parsed !== value) onChange(parsed);
    }
  };

  const openPicker = () => {
    const el = picker.current;
    if (!el) return;
    try {
      el.showPicker();
    } catch {
      el.focus();
      el.click();
    }
  };

  return (
    <span className={className} style={{ display: "inline-flex", flexDirection: "column", gap: 2 }}>
      <span style={{ position: "relative", display: "inline-flex", alignItems: "center" }}>
        <input
          id={id}
          className="input"
          inputMode="numeric"
          placeholder="dd/mm/yyyy"
          aria-label={ariaLabel}
          aria-invalid={invalid || undefined}
          title={invalid ? "Ngày không hợp lệ" : undefined}
          required={required}
          value={draft}
          maxLength={10}
          style={{ paddingRight: 36, width: "100%", minWidth: 150 }}
          onChange={(e) => type(e.target.value)}
          onBlur={() => setLeft(true)}
        />
        <button
          type="button"
          className="btn btn-sm btn-icon"
          aria-label={ariaLabel ? `Chọn ${ariaLabel.toLowerCase()} trên lịch` : "Chọn ngày trên lịch"}
          onClick={openPicker}
          style={{ position: "absolute", right: 4, border: 0, background: "transparent" }}
        >
          <CalendarDays size={16} aria-hidden />
        </button>
        {/* bộ chọn ngày gốc của trình duyệt, ẩn: chỉ dùng phần lịch bật lên */}
        <input
          ref={picker}
          type="date"
          tabIndex={-1}
          aria-hidden
          value={value}
          min={min}
          max={max}
          onChange={(e) => onChange(e.target.value)}
          style={{ position: "absolute", right: 0, bottom: 0, width: 1, height: 1, opacity: 0, pointerEvents: "none" }}
        />
      </span>
      {invalid && (
        <small role="alert" style={{ color: "var(--c-danger)" }}>
          Ngày không hợp lệ, nhập theo dd/mm/yyyy
        </small>
      )}
    </span>
  );
}
