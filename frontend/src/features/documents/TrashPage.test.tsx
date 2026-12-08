import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { TrashPage } from "./TrashPage";

const DOC = {
  id: "d1",
  title: "Hợp đồng cũ",
  category: { id: 1, name: "Hợp đồng" },
  deleted_at: "2026-12-01T00:00:00Z",
  restore_deadline: "2099-01-01T00:00:00Z",
  permissions: ["restore"],
};
const LIST = { body: { items: [DOC], total: 1, page: 1, page_size: 20 } };
const ENTRIES = {
  body: {
    items: [
      {
        id: "e1",
        title: "Văn bản số 01",
        file_name: "vb01.pdf",
        category_name: "Văn bản",
        deleted_at: "2026-12-06T16:47:00Z",
        restore_deadline: "2026-12-07T16:47:00Z",
        purged_at: "2026-12-07T17:00:00Z",
        reason: "expired",
        purged_by: null,
      },
      {
        id: "e2",
        title: "Văn bản số 02",
        file_name: "vb02.pdf",
        category_name: "Văn bản",
        deleted_at: "2026-12-08T01:00:00Z",
        restore_deadline: "2026-12-09T01:00:00Z",
        purged_at: "2026-12-08T02:00:00Z",
        reason: "manual",
        purged_by: "Quản trị",
      },
    ],
    total: 2,
    page: 1,
    page_size: 20,
  },
};

describe("Thùng rác - chờ khôi phục và nhật ký đã xóa vĩnh viễn (v0.21)", () => {
  it("người dùng thường: thấy nhật ký với trạng thái, chỉ có Khôi phục, không có Xóa ngay / Dọn sạch", async () => {
    mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/documents/trash/entries": ENTRIES,
      "GET /api/documents": LIST,
    });
    renderWithProviders(<TrashPage />);
    expect(await screen.findByRole("button", { name: "Khôi phục" })).toBeInTheDocument();
    expect(await screen.findByText("Đã quá hạn khôi phục")).toBeInTheDocument();
    expect(screen.getByText("Đã xóa vĩnh viễn trước hạn khôi phục")).toBeInTheDocument();
    expect(screen.getByText("bởi Quản trị")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Xóa ngay" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Dọn sạch thùng rác/ })).toBeNull();
  });

  it("Admin: Xóa ngay phải xác nhận, nói rõ chỉ còn dòng nhật ký", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["ADMIN"] } },
      "GET /api/documents/trash/entries": ENTRIES,
      "GET /api/documents": LIST,
      "DELETE /api/documents/d1/permanent": { status: 204, body: null },
    });
    renderWithProviders(<TrashPage />);
    await user.click(await screen.findByRole("button", { name: "Xóa ngay" }));
    const dialog = await screen.findByRole("dialog", { name: "Xóa ngay tài liệu" });
    expect(dialog).toHaveTextContent("Hợp đồng cũ");
    expect(dialog).toHaveTextContent("Đã xóa vĩnh viễn trước hạn khôi phục");
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    await user.click(within(dialog).getByRole("button", { name: "Xóa ngay" }));
    expect(calls.find((c) => c.method === "DELETE")?.url).toBe("/api/documents/d1/permanent");
  });

  it("Admin: Dọn sạch chỉ dọn nhật ký, giữ tài liệu còn hạn khôi phục", async () => {
    const user = userEvent.setup();
    mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["ADMIN"] } },
      "GET /api/documents/trash/entries": ENTRIES,
      "GET /api/documents": LIST,
      "POST /api/documents/trash/empty": { body: { purged_expired: 0, cleared: 2 } },
    });
    renderWithProviders(<TrashPage />);
    await user.click(await screen.findByRole("button", { name: /Dọn sạch thùng rác/ }));
    const dialog = await screen.findByRole("dialog", { name: "Dọn sạch thùng rác" });
    expect(dialog).toHaveTextContent("Tài liệu còn hạn khôi phục được giữ nguyên");
    await user.click(within(dialog).getByRole("button", { name: "Dọn sạch" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Đã dọn 2 dòng nhật ký");
  });
});
