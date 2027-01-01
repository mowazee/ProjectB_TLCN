/** v1.1.0: số dòng mỗi trang người dùng chọn được ở mọi danh sách có phân trang (máy chủ nhận tối đa 100). */
export const PAGE_SIZES = [10, 20, 50, 100] as const;
export const DEFAULT_PAGE_SIZE = 20;

/** Đọc số dòng từ URL; giá trị lạ (gõ tay) thì dùng mặc định. */
export function parsePageSize(raw: string | null | undefined): number {
  const n = Number(raw);
  return (PAGE_SIZES as readonly number[]).includes(n) ? n : DEFAULT_PAGE_SIZE;
}
