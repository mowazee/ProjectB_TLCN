import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { localIsoDate } from "@/shared/lib/format";
import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { AuditPage } from "./AuditPage";

describe("AuditPage - bộ lọc theo tên (v0.15)", () => {
  it("lọc theo tên người dùng, tên tài liệu; hành động chọn theo tên tiếng Việt (BUG-33)", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/audit": { body: { items: [], total: 0, page: 1, page_size: 25 } },
    });
    renderWithProviders(<AuditPage />);
    await user.type(await screen.findByLabelText("Người dùng"), "nhanvien");
    await user.type(screen.getByLabelText("Tài liệu"), "Quyết định");
    await user.selectOptions(screen.getByLabelText("Hành động"), "Đổi chia sẻ");
    await vi.waitFor(() => {
      const last = calls.filter((c) => c.url.includes("/api/audit")).at(-1)!;
      expect(last.url).toContain("user=nhanvien");
      expect(new URL(last.url, "http://x").searchParams.get("document")).toBe("Quyết định");
      expect(last.url).toContain("action=update_sharing");
    });
    expect(screen.queryByPlaceholderText(/ID/)).toBeNull();
  });

  it("cột Tên tài liệu hiện tên và liên kết tới tài liệu", async () => {
    mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/audit": {
        body: {
          items: [
            {
              id: 1,
              created_at: "2026-11-11T03:00:00Z",
              user_id: null,
              user_name: "Nhân viên A",
              action: "upload_document",
              module: "documents",
              entity_type: "document",
              entity_id: "d1",
              document_id: "d1",
              document_title: "Quyết định 12",
              result: "success",
              ip_address: null,
              state_before: null,
              state_after: null,
            },
          ],
          total: 1,
          page: 1,
          page_size: 25,
        },
      },
    });
    renderWithProviders(<AuditPage />);
    expect(await screen.findByRole("columnheader", { name: "Tên tài liệu" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Quyết định 12" }).getAttribute("href")).toBe("/documents/d1");
    // BUG-33: hành động và đối tượng hiện bằng tiếng Việt
    expect(screen.getByRole("cell", { name: "Tải tài liệu lên" })).toBeInTheDocument();
    expect(screen.queryByText("upload_document")).toBeNull();
  });

  it("BUG-12: Từ ngày sau Đến ngày thì báo lỗi, không gọi máy chủ với khoảng sai", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/audit": { body: { items: [], total: 0, page: 1, page_size: 25 } },
    });
    renderWithProviders(<AuditPage />);
    await user.clear(await screen.findByLabelText("Từ ngày"));
    await user.type(screen.getByLabelText("Từ ngày"), "31122026");
    await user.type(screen.getByLabelText("Đến ngày"), "01122026");
    expect(await screen.findByText(/Khoảng ngày không hợp lệ/)).toBeInTheDocument();
    expect(calls.some((c) => c.url.includes("date_from=2026-12-31&date_to=2026-12-01"))).toBe(false);
  });

  const empty = {
    "GET /api/auth/me": { body: SESSION },
    "GET /api/audit": { body: { items: [], total: 0, page: 1, page_size: 20 } },
  };
  const lastQuery = (calls: { url: string }[]) =>
    new URL(calls.filter((c) => c.url.includes("/api/audit")).at(-1)!.url, "http://x").searchParams;
  const daysAgo = (n: number) => {
    const d = new Date();
    d.setDate(d.getDate() - n);
    return localIsoDate(d);
  };

  it("v1.1.0: mặc định 30 ngày gần nhất; xóa Từ ngày thì xem toàn bộ", async () => {
    const user = userEvent.setup();
    const calls = mockFetch(empty);
    renderWithProviders(<AuditPage />);
    expect(await screen.findByText(/30 ngày gần nhất/)).toBeInTheDocument();
    expect(lastQuery(calls).get("date_from")).toBe(daysAgo(29));
    await user.clear(screen.getByLabelText("Từ ngày"));
    await vi.waitFor(() => expect(lastQuery(calls).get("date_from") ?? "").toBe(""));
    expect(screen.queryByText(/30 ngày gần nhất/)).toBeNull();
  });

  it("v1.1.0: chỉ chọn Đến ngày cũ hơn 30 ngày thì bỏ Từ ngày điền sẵn, không báo lỗi", async () => {
    const calls = mockFetch(empty);
    renderWithProviders(<AuditPage />);
    await userEvent.setup().type(await screen.findByLabelText("Đến ngày"), "01102026");
    await vi.waitFor(() => expect(lastQuery(calls).get("date_to")).toBe("2026-10-01"));
    expect(lastQuery(calls).get("date_from") ?? "").toBe("");
    expect(screen.queryByText(/Khoảng ngày không hợp lệ/)).toBeNull();
  });

  it("v1.1.0: mở nhật ký của một người từ trang Người dùng thì hiện toàn bộ thời gian", async () => {
    const calls = mockFetch(empty);
    renderWithProviders(<AuditPage />, { route: "/admin/audit?user_id=u1&user_name=A" });
    await screen.findByText("Không có bản ghi.");
    expect(lastQuery(calls).get("user_id")).toBe("u1");
    expect(lastQuery(calls).get("date_from") ?? "").toBe("");
  });
});
