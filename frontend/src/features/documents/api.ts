import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/shared/api/client";
import type {
  Department,
  DocumentOut,
  DocumentPatch,
  Duplicate,
  PageSummary,
  Paged,
  Sharing,
  SharingIn,
  UploadOut,
  UserLookup,
} from "@/shared/api/types";

export interface DocumentFilters {
  page: number;
  page_size: number;
  q?: string;
  category_id?: number;
  status?: string;
  approval_status?: string;
  lifecycle_status?: "active" | "deleted";
  /** v1.1.0: người tải lên / phòng ban của tài liệu (trang Thống kê) */
  owner_id?: string;
  department_id?: number;
  /** FR-13: "with_me" = tài liệu người khác chia sẻ tới mình */
  shared?: "with_me";
  /** FR-19: mặc định ẩn tài liệu hết hiệu lực */
  include_expired?: boolean;
  validity?: string;
  /** v0.22: nhãn phụ, vd. returned_unpublished (Trả lại – Hủy xuất bản) */
  mark?: string;
  /** v0.22: ngày tải lên (bao gồm), YYYY-MM-DD */
  date_from?: string;
  date_to?: string;
}

export const documentKeys = {
  all: ["documents"] as const,
  list: (f: DocumentFilters) => ["documents", "list", f] as const,
  detail: (id: string) => ["documents", "detail", id] as const,
  pages: (id: string) => ["documents", "pages", id] as const,
  sharing: (id: string) => ["documents", "sharing", id] as const,
};

export function useDocuments(filters: DocumentFilters, enabled = true) {
  return useQuery({
    queryKey: documentKeys.list(filters),
    queryFn: () => api<Paged<DocumentOut>>("/api/documents", { query: { ...filters } }),
    placeholderData: (prev) => prev,
    enabled,
  });
}

export function useDocument(id: string) {
  return useQuery({ queryKey: documentKeys.detail(id), queryFn: () => api<DocumentOut>(`/api/documents/${id}`) });
}

export function usePages(id: string, enabled = true) {
  return useQuery({
    queryKey: documentKeys.pages(id),
    queryFn: () => api<PageSummary[]>(`/api/documents/${id}/pages`),
    enabled,
  });
}

export function useUpload() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (form: FormData) => api<UploadOut>("/api/documents", { form }),
    onSuccess: () => client.invalidateQueries({ queryKey: documentKeys.all }),
  });
}

/** v0.23: SHA-256 (hex) của file, tính trên trình duyệt; null khi trình duyệt không hỗ trợ (vd. trang http). */
export async function sha256Hex(file: Blob): Promise<string | null> {
  try {
    if (!globalThis.crypto?.subtle) return null;
    const digest = await globalThis.crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
  } catch {
    return null;
  }
}

/** v0.23: tài liệu trùng file hoặc trùng tiêu đề trong phạm vi được xem - chỉ để cảnh báo, không chặn tải lên. */
export function checkDuplicates(body: { sha256?: string | null; title?: string | null }) {
  return api<Duplicate[]>("/api/documents/duplicates", { method: "POST", json: body });
}

export function useUpdateDocument(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (patch: DocumentPatch) => api<DocumentOut>(`/api/documents/${id}`, { method: "PATCH", json: patch }),
    onSuccess: (doc) => {
      client.setQueryData(documentKeys.detail(id), doc);
      client.invalidateQueries({ queryKey: documentKeys.all });
    },
  });
}

export interface ValidityInput {
  validity_status: string;
  valid_until?: string | null;
  reason?: string;
}

/** FR-19: đổi hiệu lực (đã duyệt/xuất bản bắt buộc lý do). */
export function useUpdateValidity(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: ValidityInput) =>
      api<DocumentOut>(`/api/documents/${id}/validity`, { method: "PUT", json: body }),
    onSuccess: (doc) => {
      client.setQueryData(documentKeys.detail(id), doc);
      client.invalidateQueries({ queryKey: documentKeys.all });
    },
  });
}

export function useDeleteDocument() {
  const client = useQueryClient();
  return useMutation({
    // v0.17: confirmBorrows - người xóa đã xác nhận ghi nhận trả hồ sơ đang mượn / từ chối yêu cầu mượn đang chờ
    mutationFn: ({ id, confirmBorrows }: { id: string; confirmBorrows?: boolean }) =>
      api<void>(`/api/documents/${id}`, {
        method: "DELETE",
        query: confirmBorrows ? { confirm_borrows: true } : undefined,
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: documentKeys.all }),
  });
}

/** Admin "Xóa ngay": xóa vĩnh viễn trước hạn khôi phục một tài liệu trong thùng rác (v0.20-v0.21). */
export function usePurgeDocument() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/api/documents/${id}/permanent`, { method: "DELETE" }),
    onSuccess: () => client.invalidateQueries({ queryKey: documentKeys.all }),
  });
}

/** v0.21: Admin dọn sạch thùng rác - xóa nhật ký tài liệu đã xóa vĩnh viễn và tài liệu đã quá hạn còn sót. */
export function useEmptyTrash() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api<{ purged_expired: number; cleared: number }>("/api/documents/trash/empty", { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: documentKeys.all }),
  });
}

export function useRestoreDocument() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<DocumentOut>(`/api/documents/${id}/restore`, { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: documentKeys.all }),
  });
}

export const fileUrl = (id: string) => `/api/documents/${id}/file`;
export const pageImageUrl = (id: string, page: number) => `/api/documents/${id}/pages/${page}/image`;

// ---------------------------------------------------------------- FR-13 chia sẻ (v0.8)
export function useSharing(id: string, enabled: boolean) {
  return useQuery({
    queryKey: documentKeys.sharing(id),
    queryFn: () => api<Sharing>(`/api/documents/${id}/sharing`),
    enabled,
  });
}

export function useSaveSharing(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (data: SharingIn) => api<Sharing>(`/api/documents/${id}/sharing`, { method: "PUT", json: data }),
    onSuccess: (sharing) => {
      client.setQueryData(documentKeys.sharing(id), sharing);
      client.invalidateQueries({ queryKey: documentKeys.all }); // nhãn chế độ ở chi tiết và danh sách
    },
  });
}

/** Phòng ban để chọn chia sẻ (GET /api/departments mở cho mọi người dùng đã đăng nhập). */
export function useDepartmentOptions(enabled: boolean) {
  return useQuery({
    queryKey: ["departments"],
    queryFn: () => api<Department[]>("/api/departments"),
    staleTime: 60_000,
    enabled,
  });
}

/** Tra cứu người dùng để chia sẻ: chỉ gọi khi gõ đủ 2 ký tự (server cũng chặn). */
export function useUserLookup(q: string) {
  const term = q.trim();
  return useQuery({
    queryKey: ["users", "lookup", term],
    queryFn: () => api<UserLookup[]>("/api/users/lookup", { query: { q: term } }),
    enabled: term.length >= 2,
    staleTime: 30_000,
    placeholderData: (prev) => prev,
  });
}
