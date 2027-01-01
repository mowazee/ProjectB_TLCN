import { useState } from "react";

import { ApprovalBadge, Badge, EmptyState, ErrorBox, Field, Loading, Modal } from "@/shared/components/ui";
import { formatDateTime } from "@/shared/lib/format";
import type { DocumentSlotProps } from "@/shared/types/feature";
import { ValidityBadge, ValidityPicker, validityIncomplete, type ValidityValue } from "@/shared/components/validity";

import { useCategories } from "@/shared/hooks/useCategories";
import { useSession } from "@/shared/session";

import { useApprovalAction, useApprovalHistory, useApprovalState, usePhysicalCopyChoices } from "./api";
import { CHECKLIST } from "./checklist";
import { NeedsReviewWarning } from "./NeedsReviewWarning";

const ACTION_LABELS: Record<string, string> = {
  submit: "Gửi duyệt",
  approve: "Duyệt",
  reject: "Từ chối",
  publish: "Xuất bản",
  unpublish: "Hủy xuất bản",
  withdraw: "Rút lại",
  return: "Trả lại cho người tải lên",
  restore: "Khôi phục từ thùng rác (về Nháp)",
};
// Thao tác bắt buộc ghi chú: lý do từ chối, ghi chú khi trả lại (D-11)
const NEEDS_COMMENT = new Set(["reject", "return"]);
// v0.21.3: cảnh báo trang OCR cần xem lại trước khi gửi duyệt / duyệt / xuất bản
const WARN_REVIEW = new Set(["submit", "approve", "publish"]);
// v0.22: duyệt lẻ phải tích 2 mục kiểm tra (như duyệt hàng loạt) và xác nhận danh mục
const APPROVE_CHECKS = [
  { id: "extraction", label: "Kết quả OCR và trường trích xuất đã kiểm tra" },
  { id: "metadata", label: "Danh mục, tiêu đề, số hiệu đã đúng" },
] as const;
const HINTS: Record<string, string> = {
  withdraw: "Tài liệu về Nháp để bạn chỉnh sửa (kể cả chạy lại OCR) rồi gửi duyệt lại.",
  unpublish: "Sau khi hủy xuất bản, Kiểm duyệt viên/Admin có thể chỉnh sửa hoặc trả lại cho người tải lên.",
  return: "Tài liệu về Nháp; người tải lên nhận thông báo kèm ghi chú và chỉnh sửa lại.",
};

/** P2-01: nút theo action server cho phép (D-11: gửi duyệt, rút lại - chủ sở hữu; duyệt, xuất bản, hủy, trả lại -
 *  Kiểm duyệt viên phòng ban / Admin); server vẫn kiểm state machine (409) và quyền (403). */
export function ApprovalActions({ document }: DocumentSlotProps) {
  const state = useApprovalState(document.id);
  const action = useApprovalAction(document.id);
  const [pending, setPending] = useState<string | null>(null);
  const [comments, setComments] = useState("");
  // D-12: khi bật mượn hồ sơ, gửi duyệt hỏi tài liệu có bản cứng không (có → chọn kho/kệ; không → Kho chung)
  const { hasFeature } = useSession();
  const askPhysical = pending === "submit" && hasFeature("borrowing");
  const physical = usePhysicalCopyChoices(document.id, askPhysical);
  const [hasCopy, setHasCopy] = useState<"yes" | "no" | null>(null);
  const [locationId, setLocationId] = useState("");
  // FR-19: gửi duyệt bắt buộc chọn hiệu lực; Kiểm duyệt viên xác nhận/sửa khi duyệt
  const [validity, setValidity] = useState<ValidityValue | null>(null);
  const [reviewAck, setReviewAck] = useState(false);
  const [categoryId, setCategoryId] = useState<string | null>(null); // null = danh mục hiện tại của tài liệu
  const [approveChecks, setApproveChecks] = useState<string[]>([]);
  const isApprove = pending === "approve";
  const categories = useCategories(true, { selectable: true });
  if (!state.data) return null;
  const unclassified = document.category_source === "pending"; // "Chưa phân loại": phải chọn danh mục thật
  const currentCategory = unclassified ? "" : String(document.category?.id ?? "");
  const chosenCategory = categoryId ?? currentCategory;
  const currentInactive =
    !unclassified && !!categories.data && !categories.data.some((c) => String(c.id) === currentCategory);
  const approveMissing = isApprove && (!chosenCategory || APPROVE_CHECKS.some((c) => !approveChecks.includes(c.id)));
  // BUG-47: sửa sau khi hủy xuất bản -> xuất bản lại phải tích đủ 4 mục kiểm tra
  const republishChecks = pending === "publish" && !!state.data.edited_since_unpublish;
  const republishMissing = republishChecks && CHECKLIST.some((c) => !approveChecks.includes(c.id));
  const reviewPages = document.needs_review_pages ?? 0;
  // BUG-42: trang chưa có nội dung / trường trích xuất chưa xác nhận -> cảnh báo, tích xác nhận mới gửi được
  const emptyPages = state.data.empty_text_pages ?? [];
  const unverified = state.data.unverified_fields ?? 0;
  const warnContent = !!pending && WARN_REVIEW.has(pending) && (emptyPages.length > 0 || unverified > 0);
  const warnReview = !!pending && WARN_REVIEW.has(pending) && (reviewPages > 0 || warnContent);

  const askValidity = pending === "submit" || pending === "approve";
  const docValidity: ValidityValue = {
    status: pending === "submit" && document.validity_status === "unspecified" ? null : document.validity_status,
    validUntil: document.valid_until ?? "",
  };
  const chosenValidity = validity ?? docValidity;
  const validityMissing = askValidity && validityIncomplete(chosenValidity);
  const validityChanged =
    chosenValidity.status !== document.validity_status || chosenValidity.validUntil !== (document.valid_until ?? "");

  const current = physical.current.data;
  const declaredLoc = current?.storage_location ?? null;
  const choice = hasCopy ?? (declaredLoc ? (declaredLoc.is_virtual ? "no" : "yes") : null);
  const chosenLoc = locationId || (declaredLoc && !declaredLoc.is_virtual ? String(declaredLoc.id) : "");
  const realLocations = physical.locations.data?.filter((l) => !l.is_virtual) ?? [];
  const physicalMissing = askPhysical && (choice === null || (choice === "yes" && !chosenLoc));

  const run = (name: string) => {
    const physicalExtra = askPhysical
      ? choice === "no"
        ? { has_physical_copy: false }
        : { has_physical_copy: true, storage_location_id: Number(chosenLoc) }
      : {};
    const sendValidity = name === "submit" || (name === "approve" && validityChanged);
    const extra = {
      ...physicalExtra,
      ...(republishChecks ? { confirmed_checks: [...approveChecks] } : {}),
      ...(name === "approve" && chosenCategory && chosenCategory !== currentCategory
        ? { category_id: Number(chosenCategory) }
        : {}),
      ...(sendValidity && chosenValidity.status
        ? {
            validity_status: chosenValidity.status,
            valid_until: chosenValidity.status === "effective_until" ? chosenValidity.validUntil : null,
          }
        : {}),
    };
    action.mutate(
      { action: name, comments: comments.trim() || undefined, ...extra },
      {
        onSuccess: () => {
          setPending(null);
          setComments("");
          setHasCopy(null);
          setLocationId("");
          setValidity(null);
          setReviewAck(false);
          setCategoryId(null);
          setApproveChecks([]);
        },
      },
    );
  };

  return (
    <>
      <ApprovalBadge status={state.data.approval_status} />
      {/* v0.22: tài liệu bị trả lại sau hủy xuất bản - khác tài liệu Nháp mới tải lên */}
      {document.marks
        ?.filter((m) => m.code !== "rejected_reason") // v0.23: lý do từ chối hiện dưới Trạng thái duyệt
        .map((m) => (
          <span key={m.code} title={m.note ? `Ghi chú: ${m.note}` : undefined}>
            <Badge tone="warn">{m.label}</Badge>
          </span>
        ))}
      {state.data.allowed_actions.map((a) => (
        <button
          key={a}
          className={`btn ${a === "approve" || a === "publish" ? "btn-primary" : a === "reject" ? "btn-danger" : ""}`}
          onClick={() => setPending(a)}
        >
          {ACTION_LABELS[a] ?? a}
        </button>
      ))}
      {pending && (
        <Modal
          title={`${ACTION_LABELS[pending]}: ${document.title}`}
          onClose={() => {
            setPending(null);
            setValidity(null);
            setReviewAck(false);
            setCategoryId(null);
            setApproveChecks([]);
            action.reset();
          }}
          actions={
            <button
              className="btn btn-primary"
              onClick={() => run(pending)}
              disabled={
                action.isPending ||
                physicalMissing ||
                validityMissing ||
                (warnReview && !reviewAck) ||
                approveMissing ||
                republishMissing ||
                (NEEDS_COMMENT.has(pending) && !comments.trim())
              }
            >
              Xác nhận
            </button>
          }
        >
          <ErrorBox error={action.error} />
          {warnContent && (
            <div
              role="alert"
              className="stack"
              style={{
                gap: 6,
                padding: "10px 12px",
                borderRadius: 8,
                background: "var(--c-warn-soft)",
                borderLeft: "3px solid var(--c-warn)",
              }}
            >
              <strong style={{ color: "var(--c-warn)" }}>Nội dung tài liệu có thể chưa hoàn chỉnh</strong>
              <ul style={{ margin: 0 }}>
                {emptyPages.length > 0 && (
                  <li>
                    {emptyPages.length === 1 ? "Trang" : `${emptyPages.length} trang`} {emptyPages.join(", ")} chưa có
                    nội dung (OCR trống hoặc đã xóa hết khi sửa): tìm kiếm sẽ không tìm thấy tài liệu theo các trang
                    này.
                  </li>
                )}
                {unverified > 0 && <li>Còn {unverified} trường trích xuất chưa xác nhận.</li>}
              </ul>
            </div>
          )}
          {warnReview && (
            <NeedsReviewWarning
              items={reviewPages > 0 ? [{ title: null, pages: reviewPages }] : []}
              actionLabel={ACTION_LABELS[pending]}
              checked={reviewAck}
              onChange={setReviewAck}
            />
          )}
          {warnContent && reviewPages === 0 && (
            <label className="row">
              <input type="checkbox" checked={reviewAck} onChange={(e) => setReviewAck(e.target.checked)} />
              Tôi đã biết, vẫn {ACTION_LABELS[pending].toLowerCase()}
            </label>
          )}
          {HINTS[pending] && <p className="muted">{HINTS[pending]}</p>}
          {republishChecks && (
            <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0 }}>
              <legend>
                <strong>Tài liệu đã được sửa sau khi hủy xuất bản. Xác nhận đã kiểm tra lại:</strong>
              </legend>
              {CHECKLIST.map((c) => (
                <label key={c.id} className="row">
                  <input
                    type="checkbox"
                    checked={approveChecks.includes(c.id)}
                    onChange={(e) =>
                      setApproveChecks((cur) => (e.target.checked ? [...cur, c.id] : cur.filter((x) => x !== c.id)))
                    }
                  />
                  {c.label}
                </label>
              ))}
              <small className="muted">Lịch sử duyệt sẽ ghi “Xuất bản lại sau khi sửa nội dung”.</small>
            </fieldset>
          )}
          {askValidity && (
            <>
              {pending === "approve" && (
                <p className="muted">
                  Người gửi khai báo:{" "}
                  <ValidityBadge
                    status={document.validity_status}
                    validUntil={document.valid_until}
                    expiresInDays={document.expires_in_days}
                  />
                  . Kiểm tra và sửa nếu cần.
                </p>
              )}
              <ValidityPicker value={chosenValidity} onChange={setValidity} />
            </>
          )}
          {isApprove && (
            <>
              <Field label="Danh mục" htmlFor="approve-category">
                <select
                  id="approve-category"
                  className="select"
                  value={chosenCategory}
                  onChange={(e) => setCategoryId(e.target.value)}
                >
                  {unclassified && (
                    <option value="" disabled>
                      — Chọn danh mục —
                    </option>
                  )}
                  {currentInactive && <option value={currentCategory}>{document.category?.name} (ngừng dùng)</option>}
                  {categories.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </Field>
              <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0 }}>
                <legend>
                  <strong>Xác nhận đã kiểm tra:</strong>
                </legend>
                {APPROVE_CHECKS.map((c) => (
                  <label key={c.id} className="row">
                    <input
                      type="checkbox"
                      checked={approveChecks.includes(c.id)}
                      onChange={(e) =>
                        setApproveChecks((cur) => (e.target.checked ? [...cur, c.id] : cur.filter((x) => x !== c.id)))
                      }
                    />
                    {c.label}
                  </label>
                ))}
              </fieldset>
            </>
          )}
          {askPhysical && (
            <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0 }}>
              <legend>
                <strong>Tài liệu có bản cứng không?</strong>
              </legend>
              <label className="row">
                <input type="radio" name="hc" checked={choice === "yes"} onChange={() => setHasCopy("yes")} />
                Có — chọn kho/kệ lưu trữ
              </label>
              {choice === "yes" && (
                <select
                  className="select"
                  aria-label="Kho/kệ lưu trữ"
                  value={chosenLoc}
                  onChange={(e) => setLocationId(e.target.value)}
                >
                  <option value="">— Chọn kho/kệ —</option>
                  {realLocations.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.code} - {l.name}
                    </option>
                  ))}
                </select>
              )}
              <label className="row">
                <input type="radio" name="hc" checked={choice === "no"} onChange={() => setHasCopy("no")} />
                Không — đưa vào Kho chung (tài liệu không có bản cứng, không mượn được)
              </label>
            </fieldset>
          )}
          <Field
            label={
              pending === "reject"
                ? "Lý do từ chối (bắt buộc)"
                : pending === "return"
                  ? "Ghi chú cho người tải lên (bắt buộc)"
                  : "Ghi chú"
            }
            htmlFor="cm"
          >
            <textarea
              id="cm"
              className="textarea"
              rows={3}
              value={comments}
              onChange={(e) => setComments(e.target.value)}
            />
          </Field>
        </Modal>
      )}
    </>
  );
}

export function ApprovalHistoryTab({ document }: DocumentSlotProps) {
  const history = useApprovalHistory(document.id);
  if (history.isPending) return <Loading />;
  if (history.error) return <ErrorBox error={history.error} />;
  if (!history.data?.length) return <EmptyState>Chưa có lịch sử duyệt.</EmptyState>;
  return (
    <table className="table">
      <thead>
        <tr>
          <th>Thời gian</th>
          <th>Thao tác</th>
          <th>Người thực hiện</th>
          <th>Ghi chú</th>
        </tr>
      </thead>
      <tbody>
        {history.data.map((h) => (
          <tr key={h.id}>
            <td>{formatDateTime(h.created_at)}</td>
            <td>{ACTION_LABELS[h.action] ?? h.action}</td>
            <td>{h.actor_name ?? "—"}</td>
            <td>{h.comments ?? ""}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
