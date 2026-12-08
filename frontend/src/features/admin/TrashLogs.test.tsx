import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { TrashLogsCard } from "./TrashLogs";

const ADMIN = { "GET /api/auth/me": { body: { ...SESSION, roles: ["ADMIN"] } } };

describe("Nhật ký thao tác thùng rác (v0.20)", () => {
  it("xóa nhật ký cũ hơn N ngày phải nhập lại mật khẩu, báo số dòng đã xóa", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({ ...ADMIN, "POST /api/audit/trash-logs/clear": { body: { deleted: 12 } } });
    renderWithProviders(<TrashLogsCard />);
    const days = screen.getByLabelText("Chỉ xóa nhật ký cũ hơn (ngày)");
    await user.clear(days);
    await user.type(days, "90");
    await user.click(screen.getByRole("button", { name: "Xóa nhật ký thùng rác" }));
    expect(await screen.findByRole("dialog", { name: "Xác nhận xóa nhật ký" })).toHaveTextContent("cũ hơn 90 ngày");
    await user.type(screen.getByLabelText("Mật khẩu của bạn"), "Admin@123");
    await user.click(screen.getByRole("button", { name: "Xác nhận xóa" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Đã xóa 12 dòng nhật ký");
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      older_than_days: 90,
      current_password: "Admin@123",
    });
  });

  it("sai mật khẩu: báo trong hộp thoại, không đóng", async () => {
    const user = userEvent.setup();
    mockFetch({
      ...ADMIN,
      "POST /api/audit/trash-logs/clear": {
        status: 400,
        body: {
          error: {
            code: "WRONG_PASSWORD",
            message: "Mật khẩu xác nhận không đúng",
            fields: { current_password: "wrong" },
          },
        },
      },
    });
    renderWithProviders(<TrashLogsCard />);
    await user.click(screen.getByRole("button", { name: "Xóa nhật ký thùng rác" }));
    expect(await screen.findByRole("dialog")).toHaveTextContent("TOÀN BỘ");
    await user.type(screen.getByLabelText("Mật khẩu của bạn"), "sai");
    await user.click(screen.getByRole("button", { name: "Xác nhận xóa" }));
    expect(await screen.findByText("Mật khẩu không đúng")).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "Xác nhận xóa nhật ký" })).toBeInTheDocument();
  });
});
