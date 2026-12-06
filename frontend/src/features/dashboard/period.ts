/** v0.18: khoảng thời gian của trang Tổng quan (lọc theo ngày tải lên của tài liệu, giờ Việt Nam). */
export type PeriodMode = "all" | "month" | "year" | "range";
export interface Period {
  mode: PeriodMode;
  month: string; // YYYY-MM
  year: string; // YYYY
  from: string; // YYYY-MM-DD
  to: string; // YYYY-MM-DD
}

const STORAGE_KEY = "dashboard-period";
const pad = (n: number) => String(n).padStart(2, "0");

export function defaultPeriod(now = new Date()): Period {
  const month = `${now.getFullYear()}-${pad(now.getMonth() + 1)}`;
  return { mode: "all", month, year: String(now.getFullYear()), from: "", to: "" };
}

/** Lựa chọn lần trước của người dùng (chỉ là tiện ích: lỗi đọc bộ nhớ trình duyệt thì dùng mặc định). */
export function loadPeriod(): Period {
  const base = defaultPeriod();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return base;
    const saved = JSON.parse(raw) as Partial<Period>;
    return { ...base, ...saved };
  } catch {
    return base;
  }
}

export function savePeriod(p: Period): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(p));
  } catch {
    // bộ nhớ trình duyệt bị chặn: chỉ không nhớ được lựa chọn
  }
}

/** Tham số gửi API: date_from / date_to (bao gồm cả hai ngày); bỏ trống = không giới hạn phía đó. */
export function periodRange(p: Period): { date_from?: string; date_to?: string } {
  if (p.mode === "month" && /^\d{4}-\d{2}$/.test(p.month)) {
    const [y, m] = p.month.split("-").map(Number);
    const last = new Date(y, m, 0).getDate(); // ngày 0 của tháng sau = ngày cuối tháng này
    return { date_from: `${p.month}-01`, date_to: `${p.month}-${pad(last)}` };
  }
  if (p.mode === "year" && /^\d{4}$/.test(p.year)) {
    return { date_from: `${p.year}-01-01`, date_to: `${p.year}-12-31` };
  }
  if (p.mode === "range") {
    return { ...(p.from ? { date_from: p.from } : {}), ...(p.to ? { date_to: p.to } : {}) };
  }
  return {};
}

const vnDate = (iso: string) => iso.split("-").reverse().join("/");

export function periodLabel(p: Period): string {
  const r = periodRange(p);
  if (p.mode === "month" && r.date_from) return `tháng ${p.month.slice(5)}/${p.month.slice(0, 4)}`;
  if (p.mode === "year" && r.date_from) return `năm ${p.year}`;
  if (r.date_from && r.date_to) return `từ ${vnDate(r.date_from)} đến ${vnDate(r.date_to)}`;
  if (r.date_from) return `từ ${vnDate(r.date_from)}`;
  if (r.date_to) return `đến ${vnDate(r.date_to)}`;
  return "";
}
