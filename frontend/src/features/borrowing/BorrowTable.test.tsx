import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Borrow } from "@/shared/api/types";
import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { BorrowTable } from "./BorrowTable";

const ITEM = {
  id: "b1",
  document_id: "d1",
  document_title: "Hồ sơ A",
  storage_location: "KHO-A - Kho A",
  requester_id: "u1",
  requester_name: "Nhân viên",
  approver_id: null,
  approver_name: null,
  status: "pending",
  from_date: "2026-12-20",
  to_date: "2026-12-22",
  purpose: "Đối chiếu",
  created_at: "2026-12-19T00:00:00Z",
  is_overdue: false,
  reject_reason: null,
} as Borrow;

describe("Lịch sử xử lý phiếu mượn (v0.23)", () => {
  it("ghi rõ ai duyệt, ai xác nhận trả, ai từ chối kèm lý do", async () => {
    mockFetch({ "GET /api/auth/me": { body: SESSION } });
    const returned = {
      ...ITEM,
      id: "b2",
      status: "returned",
      approver_name: "Kiểm duyệt 1",
      decided_at: "2026-12-19T03:20:00Z",
      returned_at: "2026-12-21T02:00:00Z",
      returned_by_name: "Kiểm duyệt 2",
    } as Borrow;
    const rejected = {
      ...ITEM,
      id: "b3",
      status: "rejected",
      approver_name: "Kiểm duyệt 1",
      decided_at: "2026-12-19T04:00:00Z",
      reject_reason: "Đang kiểm kê",
    } as Borrow;
    renderWithProviders(<BorrowTable items={[returned, rejected]} />);
    expect(await screen.findByText(/^Duyệt bởi Kiểm duyệt 1 · /)).toBeInTheDocument();
    expect(screen.getByText(/^Đã trả · xác nhận bởi Kiểm duyệt 2 · /)).toBeInTheDocument();
    expect(screen.getByText(/^Từ chối bởi Kiểm duyệt 1 · /)).toBeInTheDocument();
    expect(screen.getByText("Lý do: Đang kiểm kê")).toBeInTheDocument();
  });
});

describe("Từ chối cho mượn phải nhập lý do (v0.22)", () => {
  it("mở hộp thoại, chưa nhập lý do thì không từ chối được; gửi reason", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["APPROVER"], features: ["borrowing"] } },
      "POST /api/borrow-requests/b1/reject": { body: { ...ITEM, status: "rejected", reject_reason: "Đang kiểm kê" } },
    });
    renderWithProviders(<BorrowTable items={[ITEM]} />);
    await user.click(await screen.findByRole("button", { name: "Từ chối" }));
    const dialog = screen.getByRole("dialog");
    const confirm = screen.getAllByRole("button", { name: "Từ chối" }).at(-1)!;
    expect(dialog).toBeInTheDocument();
    expect(confirm).toBeDisabled();
    const input = screen.getByLabelText("Lý do từ chối (bắt buộc)");
    await user.type(input, "a"); // BUG-59: lý do tối thiểu 5 ký tự
    expect(confirm).toBeDisabled();
    await user.clear(input);
    await user.type(input, "Đang kiểm kê");
    await user.click(confirm);
    const post = calls.find((c) => c.method === "POST");
    expect(post?.url).toContain("/b1/reject");
    expect(post?.body).toEqual({ reason: "Đang kiểm kê" });
  });

  it("hiện lý do của yêu cầu đã bị từ chối", async () => {
    mockFetch({ "GET /api/auth/me": { body: SESSION } });
    renderWithProviders(<BorrowTable items={[{ ...ITEM, status: "rejected", reject_reason: "Đang kiểm kê" }]} />);
    expect(await screen.findByText("Lý do: Đang kiểm kê")).toBeInTheDocument();
  });
});

describe("Ghi nhận trả hồ sơ (BUG-27)", () => {
  it("hỏi xác nhận trước khi đổi trạng thái; Hủy thì không gọi máy chủ", async () => {
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["APPROVER"] } },
      "POST /api/borrow-requests/b1/return": { body: { ...ITEM, status: "returned" } },
    });
    const user = userEvent.setup();
    renderWithProviders(<BorrowTable items={[{ ...ITEM, status: "approved" } as Borrow]} />);
    await user.click(await screen.findByRole("button", { name: "Ghi nhận trả" }));
    const dialog = screen.getByRole("dialog", { name: "Ghi nhận trả hồ sơ" });
    expect(dialog).toHaveTextContent("không hoàn tác được");
    await user.click(within(dialog).getByRole("button", { name: "Hủy" }));
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await user.click(screen.getByRole("button", { name: "Ghi nhận trả" }));
    await user.click(screen.getByRole("button", { name: "Xác nhận đã trả" }));
    await vi.waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url.endsWith("/return"))).toBe(true));
  });
});
