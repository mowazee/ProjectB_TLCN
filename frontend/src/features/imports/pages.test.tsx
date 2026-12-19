import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { EMPTY_SLOTS, type Slots } from "@/shared/slots";
import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { HandwrittenField } from "../handwriting/components";

import { ImportPage, ImportReportPage } from "./pages";

const CATEGORIES = [
  { id: 1, name: "Hợp đồng", code: "HOP-DONG", is_active: true, is_system: false },
  { id: 9, name: "Chưa phân loại", code: "CHUA-PHAN-LOAI", is_active: true, is_system: true },
];

function renderImport(features: string[], slots: Slots = EMPTY_SLOTS) {
  const calls = mockFetch({
    "GET /api/auth/me": { body: { ...SESSION, features } },
    "GET /api/categories": { body: CATEGORIES },
    "POST /api/imports": { status: 202, body: { job_id: "j1", status: "queued", files: 1 } },
    "GET /api/imports/j1": { body: { job_id: "j1", status: "queued", progress: 0, files: [], total: 1 } },
  });
  renderWithProviders(
    <Routes>
      <Route path="/imports" element={<ImportPage />} />
      <Route path="/imports/:jobId" element={<p>Báo cáo lô</p>} />
    </Routes>,
    { route: "/imports", slots },
  );
  return calls;
}

const sentForm = (calls: ReturnType<typeof mockFetch>) =>
  calls.find((c) => c.method === "POST" && c.url.startsWith("/api/imports"))?.body as FormData;

// jsdom không coi file do user.upload gán là đã chọn khi kiểm tra required: gửi form trực tiếp
const submit = () =>
  fireEvent.submit(screen.getByRole("button", { name: "Bắt đầu nhập" }).closest("form") as HTMLFormElement);

describe("ImportPage - danh mục cho cả lô (P2-08, D-10)", () => {
  it("mặc định Danh mục gợi ý: không có ô chọn danh mục, gửi category_mode=auto", async () => {
    const user = userEvent.setup();
    const calls = renderImport(["imports", "classification"]);
    expect(await screen.findByRole("radio", { name: /Danh mục gợi ý/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.queryByLabelText("Chọn danh mục")).not.toBeInTheDocument();
    await user.upload(screen.getByLabelText(/Các file/), new File(["%PDF"], "a.pdf", { type: "application/pdf" }));
    submit();
    expect(await screen.findByText("Báo cáo lô")).toBeInTheDocument();
    const form = sentForm(calls);
    expect(form.get("category_mode")).toBe("auto");
    expect(form.get("category_id")).toBeNull();
  });

  it("Tôi chọn danh mục: ô chọn không có danh mục hệ thống; phân loại tắt thì chỉ có ô chọn", async () => {
    const user = userEvent.setup();
    renderImport(["imports", "classification"]);
    await user.click(await screen.findByRole("radio", { name: /Tôi chọn danh mục/ }));
    expect(screen.getByLabelText("Chọn danh mục")).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Chưa phân loại" })).not.toBeInTheDocument();
  });

  it("phân loại tắt: không có thẻ chọn, gửi category_mode=user", async () => {
    const user = userEvent.setup();
    const calls = renderImport(["imports"]);
    const select = await screen.findByLabelText("Danh mục");
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    await screen.findByRole("option", { name: "Hợp đồng" });
    await user.upload(screen.getByLabelText(/Các file/), new File(["%PDF"], "a.pdf", { type: "application/pdf" }));
    await user.selectOptions(select, "1");
    submit();
    await screen.findByText("Báo cáo lô");
    expect(sentForm(calls).get("category_mode")).toBe("user");
    expect(sentForm(calls).get("category_id")).toBe("1");
  });

  it("nút tải file mẫu trỏ tới ZIP manifest.csv + hướng dẫn, không hiện hướng dẫn dài", async () => {
    renderImport(["imports", "classification"]);
    const link = await screen.findByRole("link", { name: /Tải file mẫu/ });
    expect(link.getAttribute("href")).toBe("/api/imports/template.zip");
    expect(screen.queryByText(/document_code/)).not.toBeInTheDocument();
  });
});

describe("ImportReportPage - danh mục từng file", () => {
  it("hiện danh mục hiện tại và nguồn của từng tài liệu đã nhập", async () => {
    mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/imports/j1": {
        body: {
          job_id: "j1",
          status: "completed",
          progress: 100,
          error_code: null,
          queued_at: "2026-10-23T00:00:00Z",
          finished_at: "2026-10-23T00:01:00Z",
          total: 3,
          imported: 2,
          errors: 1,
          files: [
            {
              name: "a.pdf",
              status: "imported",
              document_id: "d1",
              category_name: "Hợp đồng",
              category_source: "auto",
            },
            {
              name: "b.pdf",
              status: "imported",
              document_id: "d2",
              category_name: "Chưa phân loại",
              category_source: "pending",
            },
            { name: "c.pdf", status: "error", code: "CATEGORY_NOT_FOUND", message: "Không có danh mục mã 'X'" },
          ],
        },
      },
    });
    renderWithProviders(
      <Routes>
        <Route path="/imports/:jobId" element={<ImportReportPage />} />
      </Routes>,
      { route: "/imports/j1" },
    );
    const row = async (name: string) => (await screen.findByRole("cell", { name })).closest("tr") as HTMLElement;
    expect(within(await row("a.pdf")).getByText("Tự động")).toBeInTheDocument();
    expect(within(await row("a.pdf")).getByText("Hợp đồng")).toBeInTheDocument();
    expect(within(await row("b.pdf")).getByText("Chờ phân loại")).toBeInTheDocument();
    expect(within(await row("c.pdf")).getByText("—")).toBeInTheDocument();
  });
});

describe("ImportPage - lô chữ viết tay (P2-03)", () => {
  it("có ô Tài liệu viết tay như trang tải lên, gửi is_handwritten", async () => {
    const user = userEvent.setup();
    const calls = renderImport(["imports"], { ...EMPTY_SLOTS, uploadFields: [HandwrittenField] });
    await screen.findByRole("option", { name: "Hợp đồng" });
    await user.click(screen.getByRole("checkbox", { name: /Tài liệu viết tay/ }));
    await user.upload(screen.getByLabelText(/Các file/), new File(["%PDF"], "a.pdf", { type: "application/pdf" }));
    await user.selectOptions(screen.getByLabelText("Danh mục"), "1");
    submit();
    await screen.findByText("Báo cáo lô");
    expect(sentForm(calls).get("is_handwritten")).toBe("true");
  });
});

describe("Lô gần đây (v0.24)", () => {
  it("lấy 5 lô mới nhất từ máy chủ, hiện thời gian, trạng thái, số file đã nhập", async () => {
    const job = (id: string, status: string, result: object | null) => ({
      id,
      document_id: null,
      kind: "BULK_IMPORT",
      status,
      progress: 100,
      attempt: 1,
      max_attempts: 3,
      error_code: null,
      error_message: null,
      result,
      queued_at: "2026-12-20T03:05:00Z",
      started_at: null,
      finished_at: null,
      queue_name: "default",
      document_title: null,
      stale: false,
    });
    const calls = mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/categories": { body: CATEGORIES },
      "GET /api/jobs": {
        body: {
          items: [job("j1", "completed", { imported: 3, total: 4 }), job("j2", "processing", null)],
          total: 2,
          page: 1,
          page_size: 5,
        },
      },
    });
    renderWithProviders(<ImportPage />, { route: "/imports" });
    expect(await screen.findByRole("heading", { name: "Lô gần đây" })).toBeInTheDocument();
    const links = screen.getAllByRole("link", { name: /^Lô lúc \d{2}:\d{2} \d{2}\/\d{2}\/2026$/ });
    expect(links.map((a) => a.getAttribute("href"))).toEqual(["/imports/j1", "/imports/j2"]);
    expect(screen.getByText(/3\/4 file đã nhập/)).toBeInTheDocument();
    const list = calls.find((c) => c.url.startsWith("/api/jobs"));
    expect(list?.url).toContain("kind=BULK_IMPORT");
    expect(list?.url).toContain("page_size=5");
  });
});
