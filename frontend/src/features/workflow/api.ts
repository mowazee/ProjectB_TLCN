import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/shared/api/client";
import type {
  ApprovalEntry,
  ApprovalState,
  BulkReviewOut,
  Paged,
  ReviewItem,
  StorageLocation,
} from "@/shared/api/types";

export function useApprovalState(docId: string) {
  return useQuery({
    queryKey: ["approval", docId],
    queryFn: () => api<ApprovalState>(`/api/documents/${docId}/approval`),
  });
}

export function useApprovalHistory(docId: string) {
  return useQuery({
    queryKey: ["approval", docId, "history"],
    queryFn: () => api<ApprovalEntry[]>(`/api/documents/${docId}/approvals`),
  });
}

export interface ApprovalActionInput {
  action: string;
  comments?: string;
  /** D-12 (submit khi bật borrowing): có bản cứng không, kho/kệ khi có */
  has_physical_copy?: boolean;
  storage_location_id?: number;
  /** FR-19: submit (bắt buộc), approve (khi Kiểm duyệt viên sửa) */
  validity_status?: string;
  valid_until?: string | null;
  /** BUG-47: xuất bản lại tài liệu đã sửa sau khi hủy xuất bản */
  confirmed_checks?: string[];
}

export function usePhysicalCopyChoices(docId: string, enabled: boolean) {
  const locations = useQuery({
    queryKey: ["locations"],
    queryFn: () => api<StorageLocation[]>("/api/storage-locations"),
    enabled,
  });
  const current = useQuery({
    queryKey: ["doc-location", docId],
    queryFn: () =>
      api<{ storage_location: StorageLocation | null; has_physical_copy?: boolean | null }>(
        `/api/documents/${docId}/storage-location`,
      ),
    enabled,
  });
  return { locations, current };
}

export function useApprovalAction(docId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ action, comments, ...extra }: ApprovalActionInput) =>
      api<ApprovalState>(`/api/documents/${docId}/approval/${action}`, {
        method: "POST",
        json: { comments, ...extra },
      }),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["approval", docId] });
      client.invalidateQueries({ queryKey: ["documents"] });
      client.invalidateQueries({ queryKey: ["reviews"] });
      client.invalidateQueries({ queryKey: ["doc-location", docId] });
    },
  });
}

export type ReviewQueue = "pending_review" | "approved";

/** Hàng chờ duyệt (pending_review) hoặc chờ xuất bản (approved, v0.21.3). */
export function useReviews(
  page: number,
  pageSize: number,
  includeExpired = true,
  status: ReviewQueue = "pending_review",
) {
  return useQuery({
    queryKey: ["reviews", status, page, pageSize, includeExpired],
    queryFn: () =>
      api<Paged<ReviewItem>>("/api/reviews", {
        query: {
          page,
          page_size: pageSize,
          include_expired: includeExpired ? undefined : false,
          status: status === "approved" ? status : undefined,
        },
      }),
  });
}

export interface BulkReviewInput {
  action: "approve" | "approve_publish" | "publish" | "reject";
  document_ids: string[];
  comments?: string;
  confirmed_checks?: string[];
}

/** FR-20: duyệt / duyệt và xuất bản / từ chối hàng loạt (tối đa 20). */
export function useBulkReview() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: BulkReviewInput) => api<BulkReviewOut>("/api/reviews/bulk", { method: "POST", json: body }),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["reviews"] });
      client.invalidateQueries({ queryKey: ["documents"] });
      client.invalidateQueries({ queryKey: ["approval"] });
    },
  });
}
