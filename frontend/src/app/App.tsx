import { QueryClientProvider } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { BrowserRouter, matchRoutes, useRoutes, type RouteObject } from "react-router";

import { ForgotPasswordPage, LoginPage, RequireAuth, ResetPasswordPage } from "@/features/auth";
import { PublicSharePage } from "@/features/documents";
import { SessionProvider, useSession } from "@/shared/session";
import { SlotsProvider } from "@/shared/slots";

import { AppLayout, NotFound } from "./AppLayout";
import { createQueryClient } from "./queryClient";
import { collectSlots, enabledManifests, navItems, routeRoles } from "./registry";

export function AppRoutes() {
  const { features, hasRole } = useSession();
  const enabled = useMemo(() => enabledManifests(features), [features]);
  const slots = useMemo(() => collectSlots(enabled), [enabled]);
  const nav = navItems(enabled, hasRole);
  // BUG-01: sau đăng nhập chỉ quay lại trang cũ khi đường dẫn có thật và người vừa đăng nhập được mở
  const appRoutes: RouteObject[] = enabled.flatMap((m) => m.routes ?? []);
  const canReturnTo = (to: string) => {
    const matches = matchRoutes([{ path: "/", children: appRoutes }], to.split(/[?#]/)[0]);
    const leaf: RouteObject | undefined = matches?.[matches.length - 1]?.route;
    if (!leaf || leaf.path === "/") return false;
    const roles = routeRoles(enabled, leaf.index ? "/" : leaf.path);
    return !roles || hasRole(...roles);
  };
  const routes = useRoutes([
    { path: "/login", element: <LoginPage canReturnTo={canReturnTo} /> },
    { path: "/forgot-password", element: <ForgotPasswordPage /> }, // v0.17: quên mật khẩu (không đăng nhập)
    { path: "/reset-password/:token", element: <ResetPasswordPage /> }, // v0.17: link trong email, 30 phút
    { path: "/s/:token", element: <PublicSharePage /> }, // FR-18: người nhận ngoài hệ thống, không đăng nhập
    {
      path: "/",
      element: (
        <RequireAuth>
          <AppLayout nav={nav} />
        </RequireAuth>
      ),
      children: [
        // v0.23: mở thẳng đường dẫn của trang theo vai trò (Duyệt, Hàng đợi, Nhập lô...) khi không có vai trò ->
        // trang chung "không có hoặc không có quyền" thay vì trang trống kèm lỗi từ máy chủ
        ...enabled.flatMap((m) =>
          (m.routes ?? []).map((r) => {
            const roles = routeRoles(enabled, r.path);
            return roles ? { ...r, element: <RequireAuth roles={roles}>{r.element}</RequireAuth> } : r;
          }),
        ),
        { path: "*", element: <NotFound /> },
      ],
    },
  ]);
  return <SlotsProvider value={slots}>{routes}</SlotsProvider>;
}

export function App() {
  const [client] = useState(createQueryClient);
  return (
    <QueryClientProvider client={client}>
      <SessionProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </SessionProvider>
    </QueryClientProvider>
  );
}
