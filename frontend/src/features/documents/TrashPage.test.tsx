import { screen } from "@testing-library/react";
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

describe("Thùng rác - Admin xóa vĩnh viễn (v0.20)", () => {
  it("người dùng thường: chỉ có Khôi phục, không có nút xóa vĩnh viễn", async () => {
    mockFetch({ "GET /api/auth/me": { body: SESSION }, "GET /api/documents": LIST });
    renderWithProviders(<TrashPage />);
    expect(await screen.findByRole("button", { name: "Khôi phục" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Xóa vĩnh viễn" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Dọn sạch thùng rác/ })).toBeNull();
  });

  it("Admin: xóa vĩnh viễn một tài liệu phải xác nhận", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["ADMIN"] } },
      "GET /api/documents": LIST,
      "DELETE /api/documents/d1/permanent": { status: 204, body: null },
    });
    renderWithProviders(<TrashPage />);
    await user.click(await screen.findByRole("button", { name: "Xóa vĩnh viễn" }));
    const dialog = await screen.findByRole("dialog", { name: "Xóa vĩnh viễn tài liệu" });
    expect(dialog).toHaveTextContent("Hợp đồng cũ");
    expect(dialog).toHaveTextContent("không khôi phục được");
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    await user.click(screen.getAllByRole("button", { name: "Xóa vĩnh viễn" }).at(-1)!);
    expect(calls.find((c) => c.method === "DELETE")?.url).toBe("/api/documents/d1/permanent");
  });

  it("Admin: dọn sạch thùng rác, báo số đã xóa và số bỏ qua", async () => {
    const user = userEvent.setup();
    mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["ADMIN"] } },
      "GET /api/documents": LIST,
      "POST /api/documents/trash/empty": { body: { purged: 3, skipped: 1 } },
    });
    renderWithProviders(<TrashPage />);
    await user.click(await screen.findByRole("button", { name: /Dọn sạch thùng rác/ }));
    expect(await screen.findByRole("dialog", { name: "Dọn sạch thùng rác" })).toHaveTextContent("tất cả 1 tài liệu");
    await user.click(screen.getAllByRole("button", { name: "Xóa vĩnh viễn" }).at(-1)!); // nút trong hộp thoại
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Đã xóa vĩnh viễn 3 tài liệu; 1 tài liệu còn đang xử lý",
    );
  });
});
