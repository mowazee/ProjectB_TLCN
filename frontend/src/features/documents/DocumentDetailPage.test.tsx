import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { DocumentDetailPage } from "./DocumentDetailPage";

const WF_SESSION = { ...SESSION, features: ["workflow"] };
const doc = (over: Record<string, unknown>) => ({
  id: "d1",
  title: "Hợp đồng 01",
  document_code: null,
  file_name: "a.pdf",
  file_type: "PDF",
  mime_type: "application/pdf",
  bytes: 1000,
  lifecycle_status: "active",
  approval_status: "published",
  is_handwritten: false,
  category: { id: 1, name: "Hợp đồng" },
  owner: { id: SESSION.user.id, full_name: "Officer" },
  department_id: 1,
  created_at: "2026-10-18T00:00:00Z",
  updated_at: "2026-10-18T00:00:00Z",
  deleted_at: null,
  restore_deadline: null,
  total_pages: 0,
  needs_review_pages: 0,
  job_status: null,
  job_id: null,
  can_edit: true,
  share_mode: "internal",
  can_share: true,
  ...over,
});

function render(body: object, extra: Parameters<typeof mockFetch>[0] = {}) {
  const calls = mockFetch({
    "GET /api/auth/me": { body: WF_SESSION },
    ...extra,
    "GET /api/documents/d1/pages": { body: [] },
    "GET /api/documents/d1/sharing": {
      body: {
        document_id: "d1",
        share_mode: "internal",
        is_published: true,
        owner_department: { id: 1, name: "Phòng A" },
        departments: [],
        users: [],
      },
    },
    "GET /api/departments": { body: [] },
    "GET /api/documents/d1": { body },
  });
  renderWithProviders(
    <Routes>
      <Route path="/documents/:id" element={<DocumentDetailPage />} />
    </Routes>,
    { route: "/documents/d1" },
  );
  return calls;
}

describe("Lý do từ chối duyệt (v0.23)", () => {
  it("hiện ngay dưới Trạng thái duyệt", async () => {
    render(
      doc({
        approval_status: "rejected",
        marks: [{ code: "rejected_reason", label: "Lý do từ chối", note: "Thiếu chữ ký" }],
      }),
    );
    expect(await screen.findByText("Lý do: Thiếu chữ ký")).toBeInTheDocument();
  });
});

describe("Chi tiết tài liệu - chia sẻ (FR-13)", () => {
  it("chủ sở hữu tài liệu đã xuất bản: nhãn chế độ và nút Chia sẻ mở hộp thoại", async () => {
    render(doc({}));
    const btn = await screen.findByRole("button", { name: "Chia sẻ" });
    expect(btn).toBeEnabled();
    expect(screen.getByText("Nội bộ")).toBeInTheDocument();
    await userEvent.setup().click(btn);
    expect(await screen.findByRole("dialog", { name: 'Chia sẻ "Hợp đồng 01"' })).toBeInTheDocument();
  });

  it("chưa xuất bản: chủ sở hữu thấy nút mờ kèm lý do, chưa có nhãn chế độ", async () => {
    render(doc({ approval_status: "draft", can_share: false }));
    const btn = await screen.findByRole("button", { name: "Chia sẻ" });
    expect(btn).toBeDisabled();
    expect(btn).toHaveAccessibleDescription("Chỉ chia sẻ được tài liệu đã xuất bản");
    expect(screen.getByText("Áp dụng khi xuất bản")).toBeInTheDocument();
  });

  it("người được chia sẻ: không có nút Chia sẻ, Sửa, Xóa", async () => {
    render(doc({ owner: { id: "khac", full_name: "Người khác" }, can_share: false, can_edit: false }));
    await screen.findByText("Nội bộ");
    expect(screen.queryByRole("button", { name: "Chia sẻ" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Sửa thông tin/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Xóa/ })).toBeNull();
  });
});

describe("Chi tiết tài liệu - quyền sửa theo trạng thái duyệt (D-11)", () => {
  it("chủ sở hữu tài liệu Nháp: Sửa thông tin, Xóa dùng được, không có thông báo khóa", async () => {
    render(doc({ approval_status: "draft", can_share: false, permissions: ["edit", "delete", "reprocess", "submit"] }));
    expect(await screen.findByRole("button", { name: /Sửa thông tin/ })).toBeEnabled();
    expect(screen.getByRole("button", { name: /Xóa/ })).toBeEnabled();
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("không sửa được: nút Sửa thông tin mờ kèm lý do, có thông báo khóa, không có Xóa", async () => {
    const reason = "Tài liệu đang chờ duyệt: bấm Rút lại để chỉnh sửa";
    render(
      doc({ approval_status: "pending_review", can_share: false, permissions: ["withdraw"], edit_lock_reason: reason }),
    );
    const btn = await screen.findByRole("button", { name: /Sửa thông tin/ });
    expect(btn).toBeDisabled();
    expect(btn).toHaveAccessibleName(`Sửa thông tin - ${reason}`);
    expect(screen.getByRole("note")).toHaveTextContent(reason);
    expect(screen.queryByRole("button", { name: /Xóa/ })).toBeNull();
  });

  it("Admin xóa được tài liệu đã xuất bản dù không sửa được", async () => {
    render(
      doc({
        permissions: ["delete", "share"],
        edit_lock_reason: "Tài liệu đã xuất bản: cần hủy xuất bản trước khi chỉnh sửa",
      }),
    );
    expect(await screen.findByRole("button", { name: /Xóa/ })).toBeEnabled();
    expect(screen.getByRole("button", { name: /Sửa thông tin/ })).toBeDisabled();
  });
});

describe("Chi tiết tài liệu - xóa khi hồ sơ đang được mượn (v0.17)", () => {
  const MSG =
    'Hồ sơ bản cứng đang được Nguyễn Văn A mượn, bạn có muốn cập nhật trạng thái thành "Đã trả" và xóa tài liệu không?\n' +
    "Tài liệu đang có 1 yêu cầu mượn, bạn có chắc chắn muốn từ chối yêu cầu mượn và xóa tài liệu?";

  it("máy chủ báo đang mượn / có yêu cầu: hiện hộp thoại xác nhận, xác nhận thì gửi lại với confirm_borrows", async () => {
    const calls = render(doc({ approval_status: "unpublished", permissions: ["delete"] }), {
      "DELETE /api/documents/d1": (call) =>
        call.url.includes("confirm_borrows=true")
          ? { status: 204, body: null }
          : { status: 409, body: { error: { code: "DOCUMENT_HAS_BORROWS", message: MSG } } },
    });
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Xóa/ }));
    await user.click(await screen.findByRole("button", { name: "Chuyển vào thùng rác" })); // BUG-35: hộp xác nhận
    const dialog = await screen.findByRole("dialog", { name: "Xác nhận trạng thái mượn hồ sơ" });
    expect(dialog).toHaveTextContent("đang được Nguyễn Văn A mượn");
    expect(dialog).toHaveTextContent("từ chối yêu cầu mượn và xóa tài liệu?");
    expect(screen.queryByRole("alert")).toBeNull(); // không hiện như lỗi
    await user.click(screen.getByRole("button", { name: /Xác nhận và xóa/ }));
    const deletes = calls.filter((c) => c.method === "DELETE");
    expect(deletes.map((c) => c.url)).toEqual(["/api/documents/d1", "/api/documents/d1?confirm_borrows=true"]);
  });

  it("bấm Hủy: đóng hộp thoại, không xóa", async () => {
    const calls = render(doc({ approval_status: "unpublished", permissions: ["delete"] }), {
      "DELETE /api/documents/d1": { status: 409, body: { error: { code: "DOCUMENT_HAS_BORROWS", message: MSG } } },
    });
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Xóa/ }));
    await user.click(await screen.findByRole("button", { name: "Chuyển vào thùng rác" })); // BUG-35: hộp xác nhận
    await screen.findByRole("dialog", { name: "Xác nhận trạng thái mượn hồ sơ" });
    await user.click(screen.getByRole("button", { name: "Hủy" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(calls.filter((c) => c.method === "DELETE")).toHaveLength(1);
  });
});

describe("Chi tiết tài liệu - không xóa tài liệu đang trong hàng chờ (v1.1.0)", () => {
  it.each([
    ["pending_review", /đang chờ duyệt/],
    ["approved", /đang chờ xuất bản/],
  ])("Admin xem tài liệu %s: nút Xóa mờ kèm lý do", async (approval_status, reason) => {
    render(doc({ approval_status, permissions: ["edit", "restore"] }), {
      "GET /api/auth/me": { body: { ...SESSION, roles: ["ADMIN"], features: ["workflow"] } },
    });
    const button = await screen.findByRole("button", { name: reason });
    expect(button).toBeDisabled();
    expect(button).toHaveTextContent("Xóa");
  });
});

describe("Chi tiết tài liệu - xóa tài liệu đã xuất bản (v0.19)", () => {
  it("đã xuất bản: bấm Xóa hiện cảnh báo phải hủy xuất bản, không gọi xóa", async () => {
    const calls = render(doc({ approval_status: "published", permissions: ["delete", "share"] }));
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Xóa/ }));
    const dialog = await screen.findByRole("dialog", { name: "Không xóa được tài liệu đã xuất bản" });
    expect(dialog).toHaveTextContent("Hủy xuất bản");
    expect(screen.queryByRole("dialog", { name: "Chuyển vào thùng rác" })).toBeNull();
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    await user.click(screen.getByRole("button", { name: "Đã hiểu" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("máy chủ chặn (409 DOCUMENT_PUBLISHED, vd. vừa được xuất bản ở tab khác): cũng hiện cảnh báo", async () => {
    render(doc({ approval_status: "approved", permissions: ["delete"] }), {
      "DELETE /api/documents/d1": {
        status: 409,
        body: {
          error: { code: "DOCUMENT_PUBLISHED", message: "Tài liệu đang xuất bản: hãy Hủy xuất bản trước khi xóa" },
        },
      },
    });
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Xóa/ }));
    await user.click(await screen.findByRole("button", { name: "Chuyển vào thùng rác" })); // BUG-35: hộp xác nhận
    expect(await screen.findByRole("dialog", { name: "Không xóa được tài liệu đã xuất bản" })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("Sửa thông tin - tiêu đề trống (BUG_QL_02)", () => {
  it("tiêu đề chỉ gồm khoảng trắng: báo tiếng Việt ngay tại form, không gửi lên máy chủ", async () => {
    const calls = render(
      doc({ approval_status: "draft", can_share: false, permissions: ["edit", "delete", "reprocess", "submit"] }),
      { "GET /api/categories": { body: [{ id: 1, code: "HOP-DONG", name: "Hợp đồng", is_active: true }] } },
    );
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Sửa thông tin/ }));
    const title = screen.getByLabelText("Tiêu đề");
    await user.clear(title);
    await user.type(title, "   ");
    await user.click(screen.getByRole("button", { name: "Lưu" }));
    expect(await screen.findByText("Tiêu đề không được để trống")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "PATCH")).toBe(false);
  });
});
