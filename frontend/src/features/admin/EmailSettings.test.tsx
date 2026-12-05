import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { EmailSettingsCard } from "./EmailSettings";

const EMAIL_ENV = {
  source: "env",
  editable: true,
  env_configured: true,
  host: "smtp.gmail.com",
  port: 587,
  security: "starttls",
  username: "hethong@gmail.com",
  from_addr: "",
  password_set: true,
  updated_at: null,
};
const ADMIN = { "GET /api/auth/me": { body: { ...SESSION, roles: ["ADMIN"] } } };

describe("Cấu hình email (v0.17)", () => {
  it("lưu cấu hình phải nhập lại mật khẩu; mật khẩu SMTP trống thì giữ nguyên", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({
      ...ADMIN,
      "GET /api/admin/settings/email": { body: EMAIL_ENV },
      "PUT /api/admin/settings/email": { body: { ...EMAIL_ENV, source: "database", host: "smtp.office365.com" } },
    });
    renderWithProviders(<EmailSettingsCard />);
    expect(await screen.findByText("Đang dùng cấu hình mặc định của server (.env)")).toBeInTheDocument();
    const host = screen.getByLabelText("Máy chủ SMTP");
    expect(host).toHaveValue("smtp.gmail.com");
    expect(screen.getByLabelText("Mật khẩu SMTP")).toHaveValue(""); // không bao giờ hiện mật khẩu
    await user.clear(host);
    await user.type(host, "smtp.office365.com");
    await user.click(screen.getByRole("button", { name: "Lưu cấu hình email" }));
    expect(calls.some((c) => c.method === "PUT")).toBe(false); // chưa gửi khi chưa xác nhận
    await user.type(await screen.findByLabelText("Mật khẩu của bạn"), "Admin@123");
    await user.click(screen.getByRole("button", { name: "Xác nhận" }));
    expect(await screen.findByText("Đang dùng cấu hình lưu trên giao diện")).toBeInTheDocument();
    const put = calls.find((c) => c.method === "PUT");
    expect(put?.body).toEqual({
      host: "smtp.office365.com",
      port: 587,
      security: "starttls",
      username: "hethong@gmail.com",
      password: "",
      from_addr: "",
      current_password: "Admin@123",
    });
  });

  it("sai mật khẩu xác nhận: báo ngay trong hộp thoại", async () => {
    const user = userEvent.setup();
    mockFetch({
      ...ADMIN,
      "GET /api/admin/settings/email": { body: EMAIL_ENV },
      "PUT /api/admin/settings/email": {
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
    renderWithProviders(<EmailSettingsCard />);
    await user.type(await screen.findByLabelText("Tài khoản"), "x");
    await user.click(screen.getByRole("button", { name: "Lưu cấu hình email" }));
    await user.type(await screen.findByLabelText("Mật khẩu của bạn"), "sai");
    await user.click(screen.getByRole("button", { name: "Xác nhận" }));
    expect(await screen.findByText("Mật khẩu không đúng")).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "Xác nhận mật khẩu" })).toBeInTheDocument();
  });

  it("gửi email thử: báo địa chỉ đã gửi hoặc lý do lỗi", async () => {
    const user = userEvent.setup();
    let fail = false;
    mockFetch({
      ...ADMIN,
      "GET /api/admin/settings/email": { body: EMAIL_ENV },
      "POST /api/admin/settings/email/test": () =>
        fail
          ? {
              status: 502,
              body: {
                error: {
                  code: "EMAIL_TEST_FAILED",
                  message: "Không gửi được thư thử: sai tài khoản hoặc mật khẩu SMTP (Gmail cần App password)",
                },
              },
            }
          : { body: { sent_to: "admin@test.vn" } },
    });
    renderWithProviders(<EmailSettingsCard />);
    await user.click(await screen.findByRole("button", { name: /Gửi email thử/ }));
    expect(await screen.findByRole("status")).toHaveTextContent("Đã gửi thư thử tới admin@test.vn");
    fail = true;
    await user.click(screen.getByRole("button", { name: /Gửi email thử/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("sai tài khoản hoặc mật khẩu SMTP");
  });

  it("server chưa đặt SETTINGS_SECRET_KEY: không sửa được, có giải thích", async () => {
    mockFetch({ ...ADMIN, "GET /api/admin/settings/email": { body: { ...EMAIL_ENV, editable: false } } });
    renderWithProviders(<EmailSettingsCard />);
    expect(await screen.findByRole("note")).toHaveTextContent("SETTINGS_SECRET_KEY");
    expect(screen.getByLabelText("Máy chủ SMTP")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Dùng cấu hình mặc định (.env)" })).toBeNull();
  });

  it("đang dùng cấu hình trên giao diện: quay về mặc định cũng phải xác nhận mật khẩu", async () => {
    const user = userEvent.setup();
    const calls = mockFetch({
      ...ADMIN,
      "GET /api/admin/settings/email": { body: { ...EMAIL_ENV, source: "database" } },
      "POST /api/admin/settings/email/reset": { body: EMAIL_ENV },
    });
    renderWithProviders(<EmailSettingsCard />);
    await user.click(await screen.findByRole("button", { name: "Dùng cấu hình mặc định (.env)" }));
    await user.type(await screen.findByLabelText("Mật khẩu của bạn"), "Admin@123");
    await user.click(screen.getByRole("button", { name: "Xác nhận" }));
    expect(await screen.findByText("Đang dùng cấu hình mặc định của server (.env)")).toBeInTheDocument();
    expect(calls.find((c) => c.url.endsWith("/reset"))?.body).toEqual({ current_password: "Admin@123" });
  });
});
