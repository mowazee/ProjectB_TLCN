import { afterEach, describe, expect, it, vi } from "vitest";

import { parsePageSize } from "./pageSize";
import { resetListFiltersOnReload, withoutListFilters } from "./listReset";

const navigation = (type: string) =>
  vi.stubGlobal("performance", { ...performance, now: () => 0, getEntriesByType: () => [{ type }] });

describe("Trang Tài liệu về bộ lọc mặc định (v1.1.0)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    window.history.replaceState(null, "", "/");
  });

  it("chỉ bỏ bộ lọc của danh sách tài liệu, giữ số dòng mỗi trang", () => {
    expect(withoutListFilters("/documents", "?status=failed&page=3")).toBe("/documents");
    expect(withoutListFilters("/documents", "?q=a&page_size=50")).toBe("/documents?page_size=50");
    expect(withoutListFilters("/admin/audit", "?user=a")).toBe("/admin/audit?user=a");
  });

  it("tải lại trang thì bỏ bộ lọc trên URL; mở link bình thường thì giữ", () => {
    window.history.replaceState(null, "", "/documents?status=failed");
    navigation("navigate");
    resetListFiltersOnReload();
    expect(window.location.search).toBe("?status=failed");
    navigation("reload");
    resetListFiltersOnReload();
    expect(window.location.pathname + window.location.search).toBe("/documents");
  });

  it("số dòng lạ trên URL thì dùng mặc định 20", () => {
    expect(parsePageSize("50")).toBe(50);
    expect(parsePageSize("7")).toBe(20);
    expect(parsePageSize(null)).toBe(20);
  });
});
