import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router";
import { describe, expect, it } from "vitest";

import { useUrlFilters } from "./useUrlFilters";

function wrapper(route: string) {
  return ({ children }: { children: ReactNode }) => <MemoryRouter initialEntries={[route]}>{children}</MemoryRouter>;
}

describe("BUG-61: bộ lọc lưu trên URL", () => {
  it("đọc bộ lọc từ URL (giữ khi tải lại trang) và ghi lại khi đổi; giá trị mặc định không ghi", () => {
    const { result } = renderHook(() => ({ f: useUrlFilters({ status: "", page: "1" }), loc: useLocation() }), {
      wrapper: wrapper("/borrow-requests?status=pending&user_id=u1"),
    });
    expect(result.current.f[0]).toEqual({ status: "pending", page: "1" });
    act(() => result.current.f[1]({ status: "returned", page: "2" }));
    expect(result.current.loc.search).toBe("?status=returned&user_id=u1&page=2");
    act(() => result.current.f[1]({ status: "", page: "1" }));
    expect(result.current.loc.search).toBe("?user_id=u1");
  });
});
