import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { NoAccessPage } from "@/shared/components/NoAccessPage";
import { Loading } from "@/shared/components/ui";
import { useSession } from "@/shared/session";

/** Route guard chỉ cải thiện trải nghiệm; server mới là nơi quyết định quyền (SDD mục 14). */
export function RequireAuth({ children, roles }: { children: ReactNode; roles?: string[] }) {
  const { session, lastUserId, loading, hasRole } = useSession();
  const location = useLocation();
  if (loading) return <Loading />;
  if (!session) {
    // uid: trang đăng nhập chỉ quay lại "from" khi chính người này đăng nhập lại (xem LoginPage)
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search, uid: lastUserId }} />;
  }
  if (roles && !hasRole(...roles)) return <NoAccessPage />;
  return <>{children}</>;
}
