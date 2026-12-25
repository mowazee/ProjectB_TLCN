/** v0.18: khoảng thời gian lọc theo ngày tải lên của tài liệu (giờ Việt Nam) - Tổng quan; v0.22 thêm trang Tài liệu. */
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

const storageKey = (userId?: string | null) => (userId ? `${STORAGE_KEY}:${userId}` : STORAGE_KEY);

/** Lựa chọn lần trước của người dùng (chỉ là tiện ích: lỗi đọc bộ nhớ trình duyệt thì dùng mặc định).
 *  BUG-22: lưu theo từng tài khoản - người khác đăng nhập trên cùng trình duyệt thấy bộ lọc mặc định.
 *  BUG-23: khoảng thời gian đã lưu mà không hợp lệ (dữ liệu cũ) thì bỏ, dùng mặc định. */
export function loadPeriod(userId?: string | null): Period {
  const base = defaultPeriod();
  try {
    const raw = window.localStorage.getItem(storageKey(userId));
    if (!raw) return base;
    const saved = { ...base, ...(JSON.parse(raw) as Partial<Period>) };
    return periodProblem(saved) ? base : saved;
  } catch {
    return base;
  }
}

/** BUG-23: chỉ nhớ khoảng thời gian hợp lệ; khoảng đang sai không ghi đè lựa chọn hợp lệ trước đó. */
export function savePeriod(p: Period, userId?: string | null): void {
  if (periodProblem(p)) return;
  try {
    window.localStorage.setItem(storageKey(userId), JSON.stringify(p));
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

/** v0.23: năm nhỏ nhất được lọc; chặn năm gõ dở trong ô ngày (vd. 0026 khi đang gõ 2026). */
export const MIN_YEAR = 2000;

/** v0.23: lỗi của khoảng thời gian (null = hợp lệ) - ngày ngoài khoảng năm 2000 đến nay, hoặc bắt đầu sau kết thúc.
 *  Có lỗi thì không gửi lọc lên máy chủ và hiện cảnh báo dưới bộ lọc. */
export function periodProblem(p: Period, now = new Date()): string | null {
  const r = periodRange(p);
  const maxYear = now.getFullYear();
  const bad = [r.date_from, r.date_to].some((d) => {
    const y = d ? Number(d.slice(0, 4)) : null;
    return y !== null && (!Number.isFinite(y) || y < MIN_YEAR || y > maxYear);
  });
  if (bad) return `Ngày không hợp lệ: chọn ngày trong khoảng năm ${MIN_YEAR} đến nay`;
  if (r.date_from && r.date_to && r.date_from > r.date_to) return "Ngày bắt đầu phải trước ngày kết thúc";
  return null;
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

const MODES: PeriodMode[] = ["all", "month", "year", "range"];

/** v0.22: khoảng thời gian trên URL (?period=year&year=2026, ?period=range&from=…&to=…) - Tổng quan truyền sang
 *  danh sách tài liệu khi bấm thẻ để hai trang cùng một tập tài liệu. */
export function periodToSearch(p: Period): Record<string, string> {
  const out: Record<string, string> = { period: p.mode };
  if (p.mode === "month") out.month = p.month;
  if (p.mode === "year") out.year = p.year;
  if (p.mode === "range") {
    if (p.from) out.from = p.from;
    if (p.to) out.to = p.to;
  }
  return out;
}

export function periodFromSearch(sp: URLSearchParams, fallback: Period): Period {
  const mode = sp.get("period") as PeriodMode | null;
  if (!mode || !MODES.includes(mode)) return fallback;
  const base = defaultPeriod();
  return {
    mode,
    month: sp.get("month") ?? base.month,
    year: sp.get("year") ?? base.year,
    from: sp.get("from") ?? "",
    to: sp.get("to") ?? "",
  };
}

/** Đường dẫn kèm khoảng thời gian, vd. withPeriod("/documents?status=failed", p). */
export function withPeriod(path: string, p: Period): string {
  const [base, query] = path.split("?");
  const sp = new URLSearchParams(query);
  for (const [k, v] of Object.entries(periodToSearch(p))) sp.set(k, v);
  return `${base}?${sp.toString()}`;
}
