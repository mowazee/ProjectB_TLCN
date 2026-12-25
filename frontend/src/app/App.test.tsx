import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { describe, expect, it } from "vitest";

import { Snippet } from "@/features/search";
import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { AppRoutes } from "./App";

function PathProbe() {
  const { pathname } = useLocation();
  return <output data-testid="path">{pathname}</output>;
}

describe("Router + session (SDD mục 13, 15)", () => {
  it("chưa đăng nhập: chuyển về /login; đăng nhập xong quay lại route dự định", async () => {
    let loggedIn = false;
    mockFetch({
      "GET /api/auth/me": () =>
        loggedIn ? { body: SESSION } : { status: 401, body: { error: { code: "UNAUTHENTICATED", message: "x" } } },
      "POST /api/auth/login": () => {
        loggedIn = true;
        return { body: SESSION };
      },
      "GET /api/search": { body: { items: [], total: 0, page: 1, page_size: 10 } },
      "GET /api/categories": { body: [] },
    });
    const user = userEvent.setup();
    // Đếm số lần trang đích được gắn vào DOM: hai lần điều hướng chồng nhau từng làm trang mount 2 lần,
    // test bắt được bản đầu rồi bản đó bị thay -> chập chờn trên CI.
    let mounts = 0;
    const observer = new MutationObserver((records) => {
      for (const r of records)
        for (const n of r.addedNodes)
          if (n instanceof HTMLElement && n.querySelector("h1,h2")?.textContent === "Tìm kiếm nội dung") mounts++;
    });
    observer.observe(document.body, { childList: true, subtree: true });
    renderWithProviders(<AppRoutes />, { route: "/search" });
    await user.type(await screen.findByLabelText("Tên đăng nhập hoặc email"), "officer");
    await user.type(screen.getByLabelText("Mật khẩu"), "secret");
    await user.click(screen.getByRole("button", { name: "Đăng nhập" }));
    const heading = await screen.findByRole("heading", { name: "Tìm kiếm nội dung" });
    await new Promise((r) => setTimeout(r, 50));
    observer.disconnect();
    expect(heading).toBeInTheDocument();
    expect(mounts).toBe(1);
  });

  // BUG-01: trang định quay lại không tồn tại (vd. /admin) hoặc vai trò không được mở -> về Tổng quan
  it.each([
    ["/admin", "/"],
    ["/admin/users", "/"], // SESSION là Nghiệp vụ, không phải Admin
    ["/search", "/search"],
  ])("đăng nhập với trang định quay lại %s thì tới %s", async (from, expected) => {
    let current: typeof SESSION | null = null;
    mockFetch({
      "GET /api/auth/me": () =>
        current ? { body: current } : { status: 401, body: { error: { code: "UNAUTHENTICATED", message: "x" } } },
      "POST /api/auth/login": () => {
        current = SESSION;
        return { body: current };
      },
      "GET /api/search": { body: { items: [], total: 0, page: 1, page_size: 10 } },
      "GET /api/categories": { body: [] },
      "GET /api/dashboard": { body: {} },
    });
    const user = userEvent.setup();
    renderWithProviders(
      <>
        <AppRoutes />
        <PathProbe />
      </>,
      { route: { pathname: "/login", state: { from, uid: SESSION.user.id } } },
    );
    await user.type(await screen.findByLabelText("Tên đăng nhập hoặc email"), "x");
    await user.type(screen.getByLabelText("Mật khẩu"), "secret");
    await user.click(screen.getByRole("button", { name: "Đăng nhập" }));
    await waitFor(() => expect(screen.getByTestId("path")).toHaveTextContent(new RegExp(`^${expected}$`)));
  });

  // Lỗi cũ: đăng xuất làm RequireAuth gắn state.from = trang đang mở trước khi chuyển sang /login, người đăng nhập
  // tiếp theo bị đưa vào trang đó. Thứ tự render này chỉ xảy ra ở trình duyệt thật (đã tái hiện bằng Playwright),
  // nên test kiểm trực tiếp quyết định của LoginPage với state mà RequireAuth để lại.
  it.each([
    ["u2", "/"], // người khác đăng nhập -> Tổng quan
    ["u1", "/search"], // chính người đó (hết phiên) -> quay lại trang đang mở
  ])("sau khi đăng xuất/hết phiên của u1, %s đăng nhập thì tới %s", async (uid, expected) => {
    let current: typeof SESSION | null = null;
    mockFetch({
      "GET /api/auth/me": () =>
        current ? { body: current } : { status: 401, body: { error: { code: "UNAUTHENTICATED", message: "x" } } },
      "POST /api/auth/login": () => {
        current = { ...SESSION, user: { ...SESSION.user, id: uid } };
        return { body: current };
      },
      "GET /api/search": { body: { items: [], total: 0, page: 1, page_size: 10 } },
      "GET /api/categories": { body: [] },
      "GET /api/dashboard": { body: {} },
    });
    const user = userEvent.setup();
    renderWithProviders(
      <>
        <AppRoutes />
        <PathProbe />
      </>,
      { route: { pathname: "/login", state: { from: "/search", uid: "u1" } } },
    );
    await user.type(await screen.findByLabelText("Tên đăng nhập hoặc email"), "x");
    await user.type(screen.getByLabelText("Mật khẩu"), "secret");
    await user.click(screen.getByRole("button", { name: "Đăng nhập" }));
    await waitFor(() => expect(screen.getByTestId("path")).toHaveTextContent(new RegExp(`^${expected}$`)));
  });

  it("v0.25: hiện phiên bản hệ thống ở màn hình đăng nhập và thanh bên", async () => {
    let loggedIn = false;
    mockFetch({
      "GET /api/auth/me": () =>
        loggedIn ? { body: SESSION } : { status: 401, body: { error: { code: "UNAUTHENTICATED", message: "x" } } },
      "POST /api/auth/login": () => {
        loggedIn = true;
        return { body: SESSION };
      },
      "GET /api/search": { body: { items: [], total: 0, page: 1, page_size: 10 } },
      "GET /api/categories": { body: [] },
    });
    const user = userEvent.setup();
    renderWithProviders(<AppRoutes />, { route: "/search" });
    const version = /Phiên bản hiện tại: \d+\.\d+\.\d+/;
    expect(await screen.findByText(version)).toBeInTheDocument();
    await user.type(screen.getByLabelText("Tên đăng nhập hoặc email"), "officer");
    await user.type(screen.getByLabelText("Mật khẩu"), "secret");
    await user.click(screen.getByRole("button", { name: "Đăng nhập" }));
    await screen.findByRole("heading", { name: "Tìm kiếm nội dung" });
    expect(screen.getByText(version)).toBeInTheDocument();
  });

  it("menu chỉ sáng một mục: ở Thùng rác không sáng cả Tài liệu (v0.7)", async () => {
    mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/documents": { body: { items: [], total: 0, page: 1, page_size: 20 } },
    });
    renderWithProviders(<AppRoutes />, { route: "/documents/trash" });
    expect(await screen.findByRole("link", { name: "Thùng rác" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Tài liệu" })).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("group", { name: "Tài liệu" })).toBeInTheDocument();
  });

  it("đăng nhập sai: hiển thị lỗi từ envelope", async () => {
    mockFetch({
      "GET /api/auth/me": { status: 401, body: { error: { code: "UNAUTHENTICATED", message: "x" } } },
      "POST /api/auth/login": {
        status: 401,
        body: { error: { code: "INVALID_CREDENTIALS", message: "Sai tên đăng nhập hoặc mật khẩu" } },
      },
    });
    const user = userEvent.setup();
    renderWithProviders(<AppRoutes />, { route: "/login" });
    await user.type(await screen.findByLabelText("Tên đăng nhập hoặc email"), "x");
    await user.type(screen.getByLabelText("Mật khẩu"), "y");
    await user.click(screen.getByRole("button", { name: "Đăng nhập" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sai tên đăng nhập hoặc mật khẩu");
  });

  it("route P2 chỉ có khi cờ bật (tắt -> không tìm thấy trang)", async () => {
    mockFetch({ "GET /api/auth/me": { body: { ...SESSION, roles: ["APPROVER"] } } });
    renderWithProviders(<AppRoutes />, { route: "/reviews" });
    expect(await screen.findByText("Trang không có hoặc không có quyền truy cập")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Duyệt tài liệu" })).not.toBeInTheDocument();
  });

  it("v0.23: mở thẳng trang theo vai trò khi không có vai trò -> trang chung, không gọi API của trang", async () => {
    const calls = mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["OFFICER"], features: ["workflow"] } },
    });
    renderWithProviders(<AppRoutes />, { route: "/reviews" });
    expect(await screen.findByText("Trang không có hoặc không có quyền truy cập")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Về trang chủ" })).toHaveAttribute("href", "/");
    expect(calls.some((c) => c.url.startsWith("/api/reviews"))).toBe(false);
  });

  it("v0.23: tài liệu không có quyền xem / không tồn tại -> trang chung", async () => {
    mockFetch({
      "GET /api/auth/me": { body: SESSION },
      "GET /api/documents/x1": { status: 403, body: { error: { code: "FORBIDDEN", message: "Không có quyền" } } },
    });
    renderWithProviders(<AppRoutes />, { route: "/documents/x1" });
    expect(await screen.findByText("Trang không có hoặc không có quyền truy cập")).toBeInTheDocument();
    expect(screen.queryByText("Không có quyền")).not.toBeInTheDocument();
  });

  it("route P2 hiển thị khi cờ bật", async () => {
    mockFetch({
      "GET /api/auth/me": { body: { ...SESSION, roles: ["APPROVER"], features: ["workflow"] } },
      "GET /api/reviews": { body: { items: [], total: 0, page: 1, page_size: 20 } },
    });
    renderWithProviders(<AppRoutes />, { route: "/reviews" });
    expect(await screen.findByRole("heading", { name: "Hàng chờ duyệt" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Duyệt tài liệu" })).toBeInTheDocument();
  });
});

describe("Snippet tìm kiếm", () => {
  it("đánh dấu đúng vùng khớp, hiển thị như text", () => {
    const { container } = renderWithProviders(
      <Snippet hit={{ page_number: 1, snippet: "Biên bản <b>nghiệm thu</b>", match_start: 12, match_end: 22 }} />,
    );
    expect(container.querySelector("mark")?.textContent).toBe("nghiệm thu");
    expect(container.querySelector("b")).toBeNull(); // không chèn HTML
  });
});
