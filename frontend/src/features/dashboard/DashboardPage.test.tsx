import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { DashboardPage } from "./DashboardPage";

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
  extras: {},
};

function render(stats: typeof STATS) {
  mockFetch({ "GET /api/auth/me": { body: SESSION }, "GET /api/dashboard": { body: stats } });
  renderWithProviders(<DashboardPage />);
}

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
