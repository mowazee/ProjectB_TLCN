import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { DocumentOut } from "@/shared/api/types";
import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { BorrowTab } from "./pages";

const LOCS = [
  { id: 1, code: "KHO-A", name: "Kho A", is_virtual: false },
  { id: 2, code: "KHO-B", name: "Kho B", is_virtual: false },
];

function render(roles: string[]) {
  const doc = { id: "d1", title: "Hồ sơ A", approval_status: "published", can_edit: false } as DocumentOut;
  const calls = mockFetch({
    "GET /api/auth/me": { body: { ...SESSION, roles, features: ["workflow", "borrowing"] } },
    "GET /api/documents/d1/storage-location": { body: { storage_location: LOCS[0], has_physical_copy: true } },
    "GET /api/storage-locations": { body: LOCS },
    "GET /api/borrow-requests": { body: { items: [], total: 0, page: 1, page_size: 20 } },
    "PUT /api/documents/d1/storage-location": { body: { storage_location: LOCS[1], has_physical_copy: true } },
  });
  renderWithProviders(<BorrowTab document={doc} />);
  return calls;
}

describe("Vị trí kho của tài liệu đã xuất bản (v0.22)", () => {
  it("Kiểm duyệt viên đổi kho phải bấm Xác nhận vị trí lưu kho mới", async () => {
    const user = userEvent.setup();
    const calls = render(["APPROVER"]);
    const select = await screen.findByLabelText("Vị trí lưu trữ");
    await screen.findByRole("option", { name: "KHO-B - Kho B" });
    await user.selectOptions(select, "2");
    expect(calls.some((c) => c.method === "PUT")).toBe(false); // chưa lưu khi mới chọn
    await user.click(screen.getByRole("button", { name: "Xác nhận vị trí lưu kho mới" }));
    expect(calls.find((c) => c.method === "PUT")?.body).toEqual({ storage_location_id: 2 });
  });

  it("người tải lên (Nhân viên) chỉ xem vị trí", async () => {
    render(["OFFICER"]);
    expect(await screen.findByText("KHO-A - Kho A")).toBeInTheDocument();
    expect(screen.queryByLabelText("Vị trí lưu trữ")).toBeNull();
  });
});
