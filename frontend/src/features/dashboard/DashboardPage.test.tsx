import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { DashboardPage } from "./DashboardPage";
import { defaultPeriod, periodLabel, periodRange } from "@/shared/components/period/period";

// jsdom không có canvas: thay biểu đồ bằng phần tử đơn giản
vi.mock("react-chartjs-2", () => ({
  Bar: (p: { "aria-label"?: string }) => <div role="img" aria-label={p["aria-label"]} />,
}));

const STATS = {
  documents: 2,
  pages: 6,
  pages_ocr_done: 6,
  pages_needs_review: 0,
  documents_needs_review: 0,
  jobs_completed: 2,
  jobs_failed: 0,
  jobs_in_progress: 0,
  avg_confidence: null as number | null,
  by_category: [],
  by_job_status: [{ label: "completed", count: 2 }],
  documents_expiring: 0,
  extras: {} as Record<string, number>,
  date_from: null as string | null,
  date_to: null as string | null,
};

function render(stats: typeof STATS) {
  const calls = mockFetch({ "GET /api/auth/me": { body: SESSION }, "GET /api/dashboard": { body: stats } });
  renderWithProviders(<DashboardPage />);
  return calls;
}

beforeEach(() => window.localStorage.clear());

describe("Tổng quan - điểm tin cậy (v0.18)", () => {
  it("chưa có trang OCR từ ảnh: hiện '—' kèm giải thích", async () => {
    render(STATS);
    expect(await screen.findByText("Điểm tin cậy TB (confidence)")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByText(/PDF có sẵn chữ được đọc trực tiếp nên không có điểm/)).toBeInTheDocument();
  });

  it("có điểm: hiện số, không có dòng giải thích", async () => {
    render({ ...STATS, avg_confidence: 87.456 });
    expect(await screen.findByText("87.5")).toBeInTheDocument();
    expect(screen.queryByText(/không có điểm/)).toBeNull();
  });
});

describe("Tổng quan - lọc theo thời gian (v0.18)", () => {
  it("tính khoảng ngày cho tháng (kể cả tháng 2 năm nhuận), năm, từ-đến", () => {
    const base = defaultPeriod(new Date(2026, 11, 6));
    expect(base.mode).toBe("all");
    expect(periodRange(base)).toEqual({});
    expect(periodRange({ ...base, mode: "month", month: "2028-02" })).toEqual({
      date_from: "2028-02-01",
      date_to: "2028-02-29",
    });
    expect(periodRange({ ...base, mode: "year", year: "2026" })).toEqual({
      date_from: "2026-01-01",
      date_to: "2026-12-31",
    });
    expect(periodRange({ ...base, mode: "range", from: "2026-12-01", to: "" })).toEqual({ date_from: "2026-12-01" });
    expect(periodLabel({ ...base, mode: "month", month: "2026-12" })).toBe("tháng 12/2026");
    expect(periodLabel({ ...base, mode: "range", from: "2026-12-01", to: "2026-12-15" })).toBe(
      "từ 01/12/2026 đến 15/12/2026",
    );
  });

  it("chọn theo năm: gửi date_from/date_to, ghi rõ khoảng thời gian, nhóm Quy trình ghi 'hiện tại', không nhớ lựa chọn", async () => {
    const user = userEvent.setup();
    const calls = render({ ...STATS, extras: { pending_review: 3 } });
    await screen.findByText("Điểm tin cậy TB (confidence)");
    expect(calls.filter((c) => c.url.startsWith("/api/dashboard")).at(-1)?.url).toBe("/api/dashboard");
    await user.selectOptions(screen.getByLabelText("Xem theo"), "year");
    const year = String(new Date().getFullYear());
    expect(await screen.findByText(new RegExp(`Tài liệu tải lên năm ${year}`))).toBeInTheDocument();
    const last = calls.filter((c) => c.url.startsWith("/api/dashboard")).at(-1)?.url;
    expect(last).toBe(`/api/dashboard?date_from=${year}-01-01&date_to=${year}-12-31`);
    expect(window.localStorage.length).toBe(0); // v1.1.0
  });

  it("khoảng ngày ngược: báo lỗi, không gọi API với khoảng sai", async () => {
    const user = userEvent.setup();
    const calls = render(STATS);
    await screen.findByText("Điểm tin cậy TB (confidence)");
    await user.selectOptions(screen.getByLabelText("Xem theo"), "range");
    await user.type(screen.getByLabelText("Đến ngày"), "01/12/2026");
    await user.type(screen.getByLabelText("Từ ngày"), "31122026"); // v0.24: gõ dd/mm/yyyy, tự chèn "/"
    expect(await screen.findByText("Ngày bắt đầu phải trước ngày kết thúc")).toBeInTheDocument();
    expect(calls.some((c) => c.url.includes("date_from=2026-12-31&date_to=2026-12-01"))).toBe(false);
    // BUG-18: không hiện số liệu cũ dưới tiêu đề của khoảng sai
    expect(screen.queryByText("Điểm tin cậy TB (confidence)")).toBeNull();
    expect(screen.getByText(/Chưa hiện số liệu vì khoảng thời gian chưa hợp lệ/)).toBeInTheDocument();
  });

  it("v1.2.0: thẻ Tài liệu sắp hết hiệu lực mở danh sách đã lọc, không theo khoảng thời gian", async () => {
    render({ ...STATS, documents_expiring: 4 });
    const card = (await screen.findByText("Tài liệu sắp hết hiệu lực")).closest("a")!;
    expect(card).toHaveTextContent("4");
    expect(card).toHaveAttribute("href", "/documents?validity=expiring&period=all");
  });

  it("v1.1.0: luôn mở ở Tất cả, bỏ qua lựa chọn bản cũ đã lưu trên trình duyệt", async () => {
    const old = { mode: "year", month: "", year: "2025", from: "", to: "" };
    window.localStorage.setItem(`dashboard-period:${SESSION.user.id}`, JSON.stringify(old));
    const calls = render(STATS);
    expect(await screen.findByText("Điểm tin cậy TB (confidence)")).toBeInTheDocument();
    expect(screen.getByLabelText("Xem theo")).toHaveValue("all");
    expect(calls.filter((c) => c.url.startsWith("/api/dashboard")).every((c) => !c.url.includes("date_"))).toBe(true);
  });
});
