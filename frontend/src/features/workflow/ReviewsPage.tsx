import { ClipboardCheck } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router";

import type { BulkReviewOut } from "@/shared/api/types";
import { DEFAULT_PAGE_SIZE } from "@/shared/lib/pageSize";
import {
  Badge,
  EmptyState,
  ErrorBox,
  Field,
  Loading,
  Modal,
  PageHeader,
  Pagination,
  Tabs,
} from "@/shared/components/ui";
import { DocTitle } from "@/shared/components/DocTitle";
import { ValidityBadge } from "@/shared/components/validity";
import { APPROVAL_LABELS, formatDateTime } from "@/shared/lib/format";

import { useBulkReview, useReviews, type BulkReviewInput, type ReviewQueue } from "./api";
import { CHECKLIST } from "./checklist";
import { NeedsReviewWarning } from "./NeedsReviewWarning";

const BULK_MAX = 20;

const BULK_LABELS: Record<BulkReviewInput["action"], string> = {
  approve: "Duyệt",
  approve_publish: "Duyệt và xuất bản",
  publish: "Xuất bản",
  reject: "Từ chối",
};

const TABS: Record<string, { status: ReviewQueue; label: string; actions: BulkReviewInput["action"][] }> = {
  review: { status: "pending_review", label: "Chờ duyệt", actions: ["approve", "approve_publish", "reject"] },
  publish: { status: "approved", label: "Chờ xuất bản", actions: ["publish"] },
};

/** P2-01 hàng chờ duyệt + FR-20 (SDD v0.14): tích chọn tối đa 20 tài liệu để duyệt / duyệt và xuất bản / từ chối;
 *  duyệt phải tích đủ checklist, từ chối nhập lý do chung. Server xử lý từng tài liệu như thao tác lẻ.
 *  v0.21.3: tab Chờ xuất bản (?tab=publish) liệt kê tài liệu Đã duyệt để xuất bản tiếp. */
export function ReviewsPage() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "publish" ? "publish" : "review";
  const queue = TABS[tab];
  const [page, setPage] = useState(1);
  const [showExpired, setShowExpired] = useState(true); // FR-19, v0.21.3: mặc định hiện tài liệu hết hiệu lực
  const [size, setSize] = useState<number>(DEFAULT_PAGE_SIZE);
  const reviews = useReviews(page, size, showExpired, queue.status);
  const bulk = useBulkReview();
  const [selected, setSelected] = useState<string[]>([]);
  const [action, setAction] = useState<BulkReviewInput["action"] | null>(null);
  const [checks, setChecks] = useState<string[]>([]);
  const [reviewAck, setReviewAck] = useState(false); // v0.21.3: xác nhận tài liệu có trang cần xem lại
  const [comments, setComments] = useState("");
  const [result, setResult] = useState<BulkReviewOut | null>(null);

  const items = reviews.data?.items ?? [];
  const titles = new Map(items.map((r) => [r.document_id, r.title]));
  const toggle = (id: string) =>
    setSelected((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id].slice(0, BULK_MAX)));
  const pageIds = items.map((r) => r.document_id).slice(0, BULK_MAX);
  const allSelected = pageIds.length > 0 && pageIds.every((id) => selected.includes(id));
  const close = () => {
    setAction(null);
    setChecks([]);
    setComments("");
    setReviewAck(false);
    bulk.reset();
  };
  const confirm = () => {
    if (!action) return;
    bulk.mutate(
      {
        action,
        document_ids: selected,
        comments: comments.trim() || undefined,
        confirmed_checks: action === "reject" ? [] : checks,
      },
      {
        onSuccess: (out) => {
          setResult(out);
          setSelected([]);
          close();
        },
      },
    );
  };
  const needsReview =
    action && action !== "reject"
      ? items
          .filter((r) => selected.includes(r.document_id) && (r.needs_review_pages ?? 0) > 0)
          .map((r) => ({ title: r.title, pages: r.needs_review_pages ?? 0 }))
      : [];
  const ready =
    action === "reject"
      ? comments.trim().length > 0
      : CHECKLIST.every((c) => checks.includes(c.id)) && (needsReview.length === 0 || reviewAck);
  const switchTab = (id: string) => {
    setParams(id === "publish" ? { tab: "publish" } : {}, { replace: true });
    setPage(1);
    setSelected([]);
    setResult(null);
  };
  const publishing = tab === "publish";

  return (
    <div>
      <PageHeader
        icon={ClipboardCheck}
        title="Hàng chờ duyệt"
        subtitle={`Tài liệu ở trạng thái “${APPROVAL_LABELS[queue.status]}”`}
      />
      <Tabs
        tabs={Object.entries(TABS).map(([id, t]) => ({ id, label: t.label, render: () => null }))}
        active={tab}
        onChange={switchTab}
      />
      <div className="row" style={{ marginBottom: 12, flexWrap: "wrap" }}>
        <span className="muted">
          Đã chọn {selected.length}/{BULK_MAX}
        </span>
        {queue.actions.map((a) => (
          <button
            key={a}
            className={`btn ${a === "reject" ? "btn-danger" : "btn-primary"}`}
            disabled={selected.length === 0}
            onClick={() => setAction(a)}
          >
            {BULK_LABELS[a]} ({selected.length})
          </button>
        ))}
        <label className="row">
          <input
            type="checkbox"
            checked={showExpired}
            onChange={(e) => {
              setShowExpired(e.target.checked);
              setPage(1);
            }}
          />
          Hiện tài liệu hết hiệu lực
        </label>
      </div>
      <ErrorBox error={reviews.error} />
      {result && (
        <div className="card" role="status" style={{ marginBottom: 12 }}>
          <div className="row">
            <strong>Kết quả:</strong>
            <Badge tone="ok">{result.succeeded} thành công</Badge>
            {result.failed > 0 && <Badge tone="danger">{result.failed} lỗi</Badge>}
            <button className="btn" onClick={() => setResult(null)}>
              Đóng
            </button>
          </div>
          {result.failed > 0 && (
            <ul>
              {result.results
                .filter((r) => !r.ok)
                .map((r) => (
                  <li key={r.document_id}>
                    <DocTitle title={titles.get(r.document_id) ?? r.document_id} />: {r.error_message}
                  </li>
                ))}
            </ul>
          )}
        </div>
      )}
      {reviews.isPending ? (
        <Loading />
      ) : !items.length ? (
        <EmptyState>{publishing ? "Không có tài liệu chờ xuất bản." : "Không có tài liệu chờ duyệt."}</EmptyState>
      ) : (
        <>
          <table className="table">
            <thead>
              <tr>
                <th>
                  <input
                    type="checkbox"
                    aria-label="Chọn tất cả trên trang"
                    checked={allSelected}
                    onChange={() => setSelected(allSelected ? selected.filter((id) => !pageIds.includes(id)) : pageIds)}
                  />
                </th>
                <th>Tài liệu</th>
                <th>Hiệu lực</th>
                <th>{publishing ? "Người duyệt" : "Người gửi"}</th>
                <th>{publishing ? "Duyệt lúc" : "Gửi lúc"}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((r) => (
                <tr key={r.document_id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Chọn ${r.title}`}
                      checked={selected.includes(r.document_id)}
                      disabled={!selected.includes(r.document_id) && selected.length >= BULK_MAX}
                      onChange={() => toggle(r.document_id)}
                    />
                  </td>
                  <td>
                    <Link
                      to={`/documents/${r.document_id}`}
                      state={{
                        from: publishing ? "/reviews?tab=publish" : "/reviews",
                        fromLabel: publishing ? "hàng chờ xuất bản" : "hàng chờ duyệt",
                      }}
                    >
                      <DocTitle title={r.title} />
                    </Link>
                    {(r.needs_review_pages ?? 0) > 0 && (
                      <>
                        {" "}
                        <Badge tone="warn">{r.needs_review_pages} trang cần xem lại</Badge>
                      </>
                    )}
                  </td>
                  <td>
                    <ValidityBadge
                      status={r.validity_status}
                      validUntil={r.valid_until}
                      expiresInDays={r.expires_in_days}
                    />
                  </td>
                  <td>{(publishing ? r.approved_by : r.submitted_by) ?? "—"}</td>
                  <td>{formatDateTime(publishing ? r.approved_at : r.submitted_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={page}
            pageSize={size}
            total={reviews.data?.total ?? 0}
            onChange={setPage}
            onPageSizeChange={(n) => {
              setSize(n);
              setPage(1);
              setSelected([]);
            }}
          />
        </>
      )}
      {action && (
        <Modal
          title={`${BULK_LABELS[action]} ${selected.length} tài liệu`}
          onClose={close}
          actions={
            <>
              <button className="btn" onClick={close}>
                Kiểm tra lại
              </button>
              <button
                className={`btn ${action === "reject" ? "btn-danger" : "btn-primary"}`}
                onClick={confirm}
                disabled={!ready || bulk.isPending}
              >
                Xác nhận
              </button>
            </>
          }
        >
          <ErrorBox error={bulk.error} />
          {action && (
            <NeedsReviewWarning
              items={needsReview}
              actionLabel={BULK_LABELS[action]}
              checked={reviewAck}
              onChange={setReviewAck}
            />
          )}
          <ul>
            {selected.map((id) => {
              const r = items.find((x) => x.document_id === id);
              return (
                <li key={id}>
                  <DocTitle title={r?.title ?? id} />{" "}
                  {r && (
                    <ValidityBadge
                      status={r.validity_status}
                      validUntil={r.valid_until}
                      expiresInDays={r.expires_in_days}
                    />
                  )}
                </li>
              );
            })}
          </ul>
          {action === "reject" ? (
            <Field label="Lý do từ chối chung (bắt buộc)" htmlFor="bulk-reason">
              <textarea
                id="bulk-reason"
                className="textarea"
                rows={3}
                value={comments}
                onChange={(e) => setComments(e.target.value)}
              />
            </Field>
          ) : (
            <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0 }}>
              <legend>
                <strong>Xác nhận bạn đã kiểm tra các tài liệu trên:</strong>
              </legend>
              {CHECKLIST.map((c) => (
                <label key={c.id} className="row">
                  <input
                    type="checkbox"
                    checked={checks.includes(c.id)}
                    onChange={(e) =>
                      setChecks((cur) => (e.target.checked ? [...cur, c.id] : cur.filter((x) => x !== c.id)))
                    }
                  />
                  {c.label}
                </label>
              ))}
            </fieldset>
          )}
        </Modal>
      )}
    </div>
  );
}
