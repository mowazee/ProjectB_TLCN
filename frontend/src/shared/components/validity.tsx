/** FR-19 (SDD v0.14, D-14): hiệu lực tài liệu - nhãn và ô chọn dùng chung (gửi duyệt, duyệt, đổi hiệu lực). */
import { DateInput } from "@/shared/components/DateInput";
import { Badge } from "@/shared/components/ui";
import { formatExpiring, formatValidity, todayISO, VALIDITY_OPTIONS, VALIDITY_TONE } from "@/shared/lib/validity";

export function ValidityBadge({
  status,
  validUntil,
  expiresInDays,
}: {
  status?: string | null;
  validUntil?: string | null;
  /** v1.2.0: số ngày còn lại khi sắp hết hiệu lực (máy chủ tính); bỏ trống = nhãn thường. */
  expiresInDays?: number | null;
}) {
  const st = status ?? "unspecified";
  if (st === "effective_until" && typeof expiresInDays === "number") {
    return (
      <span title={formatValidity(st, validUntil)}>
        <Badge tone="warn">{formatExpiring(expiresInDays)}</Badge>
      </span>
    );
  }
  return <Badge tone={VALIDITY_TONE[st] ?? "neutral"}>{formatValidity(st, validUntil)}</Badge>;
}

export interface ValidityValue {
  status: string | null;
  validUntil: string;
}

/** BUG-14: lý do nút Lưu/Gửi bị khóa, hiện ngay dưới ô ngày (null = hợp lệ). */
export function validityProblem(v: ValidityValue): string | null {
  if (v.status !== "effective_until") return null;
  if (!v.validUntil) return "Chọn ngày hết hiệu lực.";
  if (v.validUntil < todayISO()) return "Ngày hết hiệu lực không được ở quá khứ: chọn từ hôm nay trở đi.";
  return null;
}

export function validityIncomplete(v: ValidityValue): boolean {
  return !v.status || (v.status === "effective_until" && (!v.validUntil || v.validUntil < todayISO()));
}

export function ValidityPicker({
  value,
  onChange,
  name = "validity",
}: {
  value: ValidityValue;
  onChange: (v: ValidityValue) => void;
  name?: string;
}) {
  return (
    <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0 }}>
      <legend>
        <strong>Hiệu lực của tài liệu</strong>
      </legend>
      {VALIDITY_OPTIONS.map((o) => (
        <div key={o.value} className="stack" style={{ gap: 4 }}>
          <label className="row">
            <input
              type="radio"
              name={name}
              checked={value.status === o.value}
              onChange={() => onChange({ ...value, status: o.value })}
            />
            {o.label}
          </label>
          {o.value === "effective_until" && value.status === "effective_until" && (
            <>
              <DateInput
                aria-label="Còn hiệu lực đến ngày"
                min={todayISO()}
                value={value.validUntil}
                onChange={(v) => onChange({ ...value, validUntil: v })}
              />
              {validityProblem(value) && (
                <small role="alert" style={{ color: "var(--c-danger)" }}>
                  {validityProblem(value)}
                </small>
              )}
            </>
          )}
        </div>
      ))}
    </fieldset>
  );
}
