/**
 * v1.1.0: trang Tài liệu về bộ lọc mặc định ("Tất cả") khi tải lại trang hoặc đăng nhập lại. Bộ lọc vẫn nằm trên URL nên
 * nút quay lại từ trang chi tiết (FR-07) và thẻ ở Tổng quan hoạt động như cũ; số dòng mỗi trang không phải bộ lọc nên giữ.
 */
const LIST_PATH = "/documents";

export function withoutListFilters(pathname: string, search: string): string {
  if (pathname !== LIST_PATH) return pathname + search;
  const size = new URLSearchParams(search).get("page_size");
  return size ? `${pathname}?page_size=${encodeURIComponent(size)}` : pathname;
}

/** Gọi một lần trước khi dựng ứng dụng: sửa URL trước khi router đọc nên không gọi máy chủ với bộ lọc cũ. */
export function resetListFiltersOnReload(): void {
  const [nav] = performance.getEntriesByType("navigation") as PerformanceNavigationTiming[];
  if (nav?.type !== "reload") return;
  const { pathname, search } = window.location;
  const target = withoutListFilters(pathname, search);
  if (target !== pathname + search) window.history.replaceState(window.history.state, "", target);
}
