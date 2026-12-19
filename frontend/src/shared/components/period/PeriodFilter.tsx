import { CalendarRange } from "lucide-react";

import s from "./period.module.css";
import { MIN_YEAR, periodProblem, type Period, type PeriodMode } from "./period";

/** v0.18: chọn khoảng thời gian (Tất cả, tháng, năm, từ ngày - đến ngày) - Tổng quan; v0.22 thêm trang Tài liệu. */
export function PeriodFilter({ value, onChange }: { value: Period; onChange: (p: Period) => void }) {
  const set = (patch: Partial<Period>) => onChange({ ...value, ...patch });
  const thisYear = new Date().getFullYear();
  const years = Array.from({ length: 6 }, (_, i) => String(thisYear - i));
  const problem = periodProblem(value);
  const today = new Date().toLocaleDateString("sv-SE"); // yyyy-mm-dd theo giờ máy
  return (
    <div className={s.period} role="group" aria-label="Khoảng thời gian">
      <CalendarRange size={18} aria-hidden className={s.periodIcon} />
      <select
        className="input"
        aria-label="Xem theo"
        value={value.mode}
        onChange={(e) => set({ mode: e.target.value as PeriodMode })}
      >
        <option value="all">Tất cả</option>
        <option value="month">Theo tháng</option>
        <option value="year">Theo năm</option>
        <option value="range">Từ ngày – đến ngày</option>
      </select>
      {value.mode === "month" && (
        <input
          className="input"
          type="month"
          aria-label="Tháng"
          min={`${MIN_YEAR}-01`}
          max={today.slice(0, 7)}
          value={value.month}
          onChange={(e) => set({ month: e.target.value })}
        />
      )}
      {value.mode === "year" && (
        <select className="input" aria-label="Năm" value={value.year} onChange={(e) => set({ year: e.target.value })}>
          {(years.includes(value.year) ? years : [value.year, ...years]).map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>
      )}
      {value.mode === "range" && (
        <>
          <input
            className="input"
            type="date"
            aria-label="Từ ngày"
            value={value.from}
            min={`${MIN_YEAR}-01-01`}
            max={value.to || today}
            onChange={(e) => set({ from: e.target.value })}
          />
          <span className="muted">–</span>
          <input
            className="input"
            type="date"
            aria-label="Đến ngày"
            value={value.to}
            min={value.from || `${MIN_YEAR}-01-01`}
            max={today}
            onChange={(e) => set({ to: e.target.value })}
          />
        </>
      )}
      {problem && (
        <span className={s.periodError} role="alert">
          {problem}
        </span>
      )}
    </div>
  );
}
