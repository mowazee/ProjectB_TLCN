import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { DocumentOut } from "@/shared/api/types";
import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { ApprovalActions } from "./components";

const DOC = { id: "d1", title: "Quyết định 1" } as DocumentOut;
const CATEGORIES = [
  { id: 1, name: "Quyết định", code: "QD", is_active: true, is_system: false },
  { id: 2, name: "Hợp đồng", code: "HD", is_active: true, is_system: false },
];

async function tickApproveChecks(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByLabelText("Kết quả OCR và trường trích xuất đã kiểm tra"));
  await user.click(screen.getByLabelText("Danh mục, tiêu đề, số hiệu đã đúng"));
}

function render(actions: string[], status: string) {
  const calls = mockFetch({
    "GET /api/auth/me": { body: { ...SESSION, features: ["workflow"] } },
    "GET /api/documents/d1/approval": { body: { approval_status: status, allowed_actions: actions } },
    "POST /api/documents/d1/approval/return": { body: { approval_status: "draft", allowed_actions: [] } },
    "POST /api/documents/d1/approval/withdraw": { body: { approval_status: "draft", allowed_actions: ["submit"] } },
  });
  renderWithProviders(<ApprovalActions document={DOC} />);
  return calls;
}

describe("ApprovalActions - Rút lại, Trả lại (D-11)", () => {
  it("Trả lại cho người tải lên bắt buộc ghi chú", async () => {
    const user = userEvent.setup();
    const calls = render(["publish", "return"], "unpublished");
    await user.click(await screen.findByRole("button", { name: "Trả lại cho người tải lên" }));
    const confirm = screen.getByRole("button", { name: "Xác nhận" });
    expect(confirm).toBeDisabled();
    expect(screen.getByText(/người tải lên nhận thông báo kèm ghi chú/)).toBeInTheDocument();
    await user.type(screen.getByLabelText("Ghi chú cho người tải lên (bắt buộc)"), "Bổ sung số hiệu");
    await user.click(confirm);
    const post = calls.find((c) => c.method === "POST");
    expect(post?.url).toContain("/approval/return");
    expect(post?.body).toEqual({ comments: "Bổ sung số hiệu" });
  });

  it("chủ sở hữu Rút lại không cần ghi chú", async () => {
    const user = userEvent.setup();
    const calls = render(["withdraw"], "pending_review");
    await user.click(await screen.findByRole("button", { name: "Rút lại" }));
    expect(screen.getByText(/Tài liệu về Nháp để bạn chỉnh sửa/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Xác nhận" }));
    expect(calls.some((c) => c.method === "POST" && c.url.includes("/approval/withdraw"))).toBe(true);
  });
});

describe("Gửi duyệt khai báo bản cứng (D-12)", () => {
  function renderSubmit() {
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, features: ["workflow", "borrowing"] } },
      "GET /api/documents/d1/approval": { body: { approval_status: "draft", allowed_actions: ["submit"] } },
      "GET /api/storage-locations": {
        body: [
          { id: 1, code: "KHO-A1", name: "Kho A", is_virtual: false },
          { id: 9, code: "KHO-CHUNG", name: "Kho chung (không có bản cứng)", is_virtual: true },
        ],
      },
      "GET /api/documents/d1/storage-location": { body: { storage_location: null, has_physical_copy: null } },
      "POST /api/documents/d1/approval/submit": { body: { approval_status: "pending_review", allowed_actions: [] } },
    });
    renderWithProviders(<ApprovalActions document={DOC} />);
    return calls;
  }

  it("bắt buộc chọn có/không; Có thì phải chọn kho/kệ thật", async () => {
    const user = userEvent.setup();
    const calls = renderSubmit();
    await user.click(await screen.findByRole("button", { name: "Gửi duyệt" }));
    const confirm = screen.getByRole("button", { name: "Xác nhận" });
    expect(confirm).toBeDisabled();
    await user.click(screen.getByLabelText(/Có — chọn kho\/kệ/));
    expect(confirm).toBeDisabled();
    const select = await screen.findByLabelText("Kho/kệ lưu trữ");
    expect(screen.queryByRole("option", { name: /Kho chung/ })).toBeNull();
    await user.selectOptions(select, "1");
    expect(confirm).toBeDisabled(); // FR-19: chưa chọn hiệu lực
    await user.click(screen.getByLabelText("Còn hiệu lực"));
    await user.click(confirm);
    const post = calls.find((c) => c.method === "POST");
    expect(post?.body).toEqual({
      has_physical_copy: true,
      storage_location_id: 1,
      validity_status: "effective",
      valid_until: null,
    });
  });

  it("Không có bản cứng gửi has_physical_copy=false", async () => {
    const user = userEvent.setup();
    const calls = renderSubmit();
    await user.click(await screen.findByRole("button", { name: "Gửi duyệt" }));
    await user.click(screen.getByLabelText(/Không — đưa vào Kho chung/));
    await user.click(screen.getByLabelText("Còn hiệu lực đến ngày…"));
    const confirm = screen.getByRole("button", { name: "Xác nhận" });
    expect(confirm).toBeDisabled(); // FR-19: chưa chọn ngày
    await user.type(screen.getByLabelText("Còn hiệu lực đến ngày"), "31/12/2099");
    await user.click(confirm);
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      has_physical_copy: false,
      validity_status: "effective_until",
      valid_until: "2099-12-31",
    });
  });
});

describe("Cảnh báo trang cần xem lại (v0.21.3)", () => {
  function renderWarn(actions: string[], status: string, pages: number) {
    const doc = {
      ...DOC,
      needs_review_pages: pages,
      validity_status: "effective",
      valid_until: null,
      category: { id: 1, name: "Quyết định" },
      category_source: "user",
    } as DocumentOut;
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, features: ["workflow"] } },
      "GET /api/documents/d1/approval": { body: { approval_status: status, allowed_actions: actions } },
      "POST /api/documents/d1/approval/publish": { body: { approval_status: "published", allowed_actions: [] } },
      "POST /api/documents/d1/approval/approve": { body: { approval_status: "approved", allowed_actions: [] } },
      "GET /api/categories": { body: CATEGORIES },
    });
    renderWithProviders(<ApprovalActions document={doc} />);
    return calls;
  }

  it("Xuất bản tài liệu có trang cần xem lại phải tích xác nhận", async () => {
    const user = userEvent.setup();
    const calls = renderWarn(["publish"], "approved", 2);
    await user.click(await screen.findByRole("button", { name: "Xuất bản" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Tài liệu có 2 trang cần xem lại");
    const confirm = screen.getByRole("button", { name: "Xác nhận" });
    expect(confirm).toBeDisabled();
    await user.click(screen.getByLabelText("Tôi đã biết, vẫn xuất bản"));
    await user.click(confirm);
    expect(calls.some((c) => c.method === "POST" && c.url.includes("/approval/publish"))).toBe(true);
  });

  it("Duyệt hiện cảnh báo cùng phần hiệu lực; Đóng là hủy thao tác", async () => {
    const user = userEvent.setup();
    const calls = renderWarn(["approve", "reject"], "pending_review", 1);
    await user.click(await screen.findByRole("button", { name: "Duyệt" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Tài liệu có 1 trang cần xem lại");
    expect(screen.getByRole("button", { name: "Xác nhận" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Đóng" }));
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("không có trang cần xem lại hoặc Từ chối: không cảnh báo", async () => {
    const user = userEvent.setup();
    renderWarn(["approve", "reject"], "pending_review", 0);
    await user.click(await screen.findByRole("button", { name: "Duyệt" }));
    expect(screen.queryByText(/trang cần xem lại/)).not.toBeInTheDocument();
    await tickApproveChecks(user);
    expect(screen.getByRole("button", { name: "Xác nhận" })).toBeEnabled();
  });
});

describe("Duyệt: xác nhận danh mục và 2 mục kiểm tra (v0.22)", () => {
  function renderApprove() {
    const doc = {
      ...DOC,
      needs_review_pages: 0,
      validity_status: "effective",
      valid_until: null,
      category: { id: 1, name: "Quyết định" },
      category_source: "user",
    } as DocumentOut;
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, features: ["workflow"] } },
      "GET /api/documents/d1/approval": {
        body: { approval_status: "pending_review", allowed_actions: ["approve", "reject"] },
      },
      "GET /api/categories": { body: CATEGORIES },
      "POST /api/documents/d1/approval/approve": { body: { approval_status: "approved", allowed_actions: [] } },
    });
    renderWithProviders(<ApprovalActions document={doc} />);
    return calls;
  }

  it("phải tích đủ 2 mục; giữ danh mục thì không gửi category_id", async () => {
    const user = userEvent.setup();
    const calls = renderApprove();
    await user.click(await screen.findByRole("button", { name: "Duyệt" }));
    expect(await screen.findByLabelText("Danh mục")).toHaveValue("1");
    const confirm = screen.getByRole("button", { name: "Xác nhận" });
    await user.click(screen.getByLabelText("Kết quả OCR và trường trích xuất đã kiểm tra"));
    expect(confirm).toBeDisabled();
    await user.click(screen.getByLabelText("Danh mục, tiêu đề, số hiệu đã đúng"));
    await user.click(confirm);
    const post = calls.find((c) => c.method === "POST");
    expect(post?.url).toContain("/approval/approve");
    expect(post?.body).not.toHaveProperty("category_id");
  });

  it("đổi danh mục thì gửi category_id cùng lúc với duyệt", async () => {
    const user = userEvent.setup();
    const calls = renderApprove();
    await user.click(await screen.findByRole("button", { name: "Duyệt" }));
    await screen.findByRole("option", { name: "Hợp đồng" });
    await user.selectOptions(screen.getByLabelText("Danh mục"), "2");
    await tickApproveChecks(user);
    await user.click(screen.getByRole("button", { name: "Xác nhận" }));
    expect(calls.find((c) => c.method === "POST")?.body).toMatchObject({ category_id: 2 });
  });
});
