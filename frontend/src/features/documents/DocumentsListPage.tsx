import { FileText, Files, Share2, Trash2, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router";

import {
  ApprovalBadge,
  Badge,
  EmptyState,
  ErrorBox,
  JobBadge,
  Loading,
  PageHeader,
  Pagination,
} from "@/shared/components/ui";
import { DocTitle } from "@/shared/components/DocTitle";
import { PeriodFilter } from "@/shared/components/period/PeriodFilter";
import {
  defaultPeriod,
  periodFromSearch,
  periodLabel,
  periodProblem,
  periodRange,
  periodToSearch,
  type Period,
} from "@/shared/components/period/period";
import { useCategories } from "@/shared/hooks/useCategories";
import { useDebounce } from "@/shared/hooks/useDebounce";
import { APPROVAL_LABELS, formatDateTime } from "@/shared/lib/format";
import { ValidityBadge } from "@/shared/components/validity";
import { VALIDITY_FILTERS } from "@/shared/lib/validity";
import { parsePageSize } from "@/shared/lib/pageSize";
import { useSession } from "@/shared/session";

import { useDocuments } from "./api";
import { DocumentMarks } from "./DocumentMarks";
import { useRememberListSearch } from "./backLink";
import s from "./documents.module.css";
import { ShareModeBadge } from "./sharing/ShareModeBadge";

const STATUS_OPTIONS = [
  ["", "Mọi trạng thái"],
  ["queued", "Đang chờ OCR"],
  ["processing", "Đang xử lý"],
  ["completed", "Hoàn tất"],
  ["failed", "Lỗi"],
  ["needs_review", "Có trang cần xem lại"],
] as const;

// v0.22: lọc "Bị trả lại" (sau khi duyệt hoặc hủy xuất bản) nằm chung ô Trạng thái duyệt nhưng gửi API dưới dạng nhãn (mark)
const RETURNED = "returned";
const RETURNED_MARK = "returned_unpublished";

export function DocumentsListPage() {
  const [params, setParams] = useSearchParams();
  const page = Math.max(1, Math.floor(Number(params.get("page")) || 1));
  const [q, setQ] = useState(params.get("q") ?? "");
  const debouncedQ = useDebounce(q);
  const urlQ = params.get("q") ?? "";
  // Từ khóa (đã debounce) nằm trên URL như các bộ lọc khác: nút quay lại ở trang chi tiết giữ được nó
  useEffect(() => {
    if (debouncedQ === urlQ) return;
    const next = new URLSearchParams(params);
    if (debouncedQ) next.set("q", debouncedQ);
    else next.delete("q");
    next.delete("page");
    setParams(next, { replace: true });
  }, [debouncedQ, urlQ, params, setParams]);
  const categoryId = params.get("category_id");
  const status = params.get("status") ?? "";
  const approval = params.get("approval_status") ?? "";
  const sharedWithMe = params.get("shared") === "with_me";
  // FR-19: v0.21.3 mặc định hiện cả tài liệu hết hiệu lực (khớp số liệu Tổng quan); bỏ tích -> include_expired=0
  const validity = params.get("validity") ?? "";
  // BUG-28: lọc "Hết hiệu lực" thì luôn hiện tài liệu hết hiệu lực (ô bỏ chọn bị khóa, không còn mâu thuẫn)
  const expiredOnly = validity === "expired";
  const showExpired = expiredOnly || params.get("include_expired") !== "0";
  // v0.22: lọc theo ngày tải lên; Tổng quan truyền khoảng thời gian đang chọn qua URL. v1.1.0: mặc định Tất cả (trước
  // đây là năm hiện tại nên sang năm mới danh sách trống)
  const period = periodFromSearch(params, defaultPeriod());
  const size = parsePageSize(params.get("page_size"));
  const range = periodRange(period);
  const badRange = !!periodProblem(period); // v0.23: cả năm ngoài khoảng 2000 đến nay (vd. 0026 khi đang gõ)
  const returned = approval === RETURNED; // nhãn "Trả lại – …" (không phải trạng thái duyệt)
  const { hasRole, hasFeature } = useSession();
  const workflow = hasFeature("workflow"); // FR-07 (v0.7): cột + bộ lọc trạng thái duyệt khi quy trình duyệt bật
  useRememberListSearch(useLocation().search);
  const categories = useCategories();
  const list = useDocuments(
    {
      page,
      page_size: size,
      q: urlQ || undefined,
      category_id: categoryId ? Number(categoryId) : undefined,
      status: status || undefined,
      approval_status: (workflow && !returned && approval) || undefined,
      mark: workflow && returned ? RETURNED_MARK : undefined,
      shared: workflow && sharedWithMe ? "with_me" : undefined,
      validity: validity || undefined,
      include_expired: showExpired ? undefined : false,
      ...range,
    },
    !badRange,
  ); // BUG_TK_01: khoảng thời gian sai thì không gọi máy chủ (trước đây bỏ lọc ngày -> hiện mọi tài liệu)
  const changePeriod = (p: Period) => {
    const next = new URLSearchParams(params);
    for (const k of ["period", "month", "year", "from", "to", "page"]) next.delete(k);
    for (const [k, v] of Object.entries(periodToSearch(p))) next.set(k, v);
    setParams(next, { replace: true });
  };
  const label = periodLabel(period);
  // BUG-31: số trang trên URL vượt quá số trang thật (vd. ?page=9999) -> chuyển về trang cuối
  const lastPage = list.data ? Math.max(1, Math.ceil(list.data.total / size)) : null;
  useEffect(() => {
    if (lastPage === null || page <= lastPage) return;
    const next = new URLSearchParams(params);
    if (lastPage > 1) next.set("page", String(lastPage));
    else next.delete("page");
    setParams(next, { replace: true });
  }, [lastPage, page, params, setParams]);

  const update = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next, { replace: true });
  };

  return (
    <div>
      <PageHeader
        icon={FileText}
        title="Tài liệu"
        subtitle={
          label ? `Tài liệu tải lên ${label}, trong phạm vi quyền của bạn` : "Tài liệu trong phạm vi quyền của bạn"
        }
        actions={
          <>
            {hasRole("OFFICER") && (
              <Link className="btn" to="/documents/trash">
                <Trash2 size={16} aria-hidden /> Thùng rác
              </Link>
            )}
            {hasRole("OFFICER") && (
              <Link className="btn btn-primary" to="/documents/new">
                <Upload size={16} aria-hidden /> Tải lên
              </Link>
            )}
          </>
        }
      />
      {workflow && (
        // FR-13: chuyển nhanh giữa mọi tài liệu trong phạm vi và tài liệu người khác chia sẻ tới mình
        <div className={s.views} role="group" aria-label="Phạm vi danh sách">
          {[
            { key: "", label: "Tất cả tài liệu", icon: Files },
            { key: "with_me", label: "Được chia sẻ với tôi", icon: Share2 },
          ].map(({ key, label, icon: Icon }) => (
            <button
              key={label}
              aria-pressed={(key === "with_me") === sharedWithMe}
              className={`${s.view} ${(key === "with_me") === sharedWithMe ? s.viewActive : ""}`}
              onClick={() => update("shared", key)}
            >
              <Icon size={15} aria-hidden /> {label}
            </button>
          ))}
        </div>
      )}
      <PeriodFilter value={period} onChange={changePeriod} />
      <div className={s.filters}>
        <input
          className="input"
          placeholder="Tìm theo tên tài liệu..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Tìm theo tên"
        />
        <select
          className="select"
          value={categoryId ?? ""}
          onChange={(e) => update("category_id", e.target.value)}
          aria-label="Danh mục"
        >
          <option value="">Mọi danh mục</option>
          {categories.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
              {c.is_active ? "" : " (ngừng dùng)"}
            </option>
          ))}
        </select>
        <select
          className="select"
          value={status}
          onChange={(e) => update("status", e.target.value)}
          aria-label="Trạng thái"
        >
          {STATUS_OPTIONS.map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </select>
        {workflow && (
          <select
            className="select"
            value={approval}
            onChange={(e) => update("approval_status", e.target.value)}
            aria-label="Trạng thái duyệt"
          >
            <option value="">Mọi trạng thái duyệt</option>
            {Object.entries(APPROVAL_LABELS).map(([v, label]) => (
              <option key={v} value={v}>
                {label}
              </option>
            ))}
            <option value={RETURNED}>Bị trả lại</option>
          </select>
        )}
        <select
          className="select"
          value={validity}
          onChange={(e) => update("validity", e.target.value)}
          aria-label="Hiệu lực"
        >
          <option value="">Mọi hiệu lực</option>
          {Object.entries(VALIDITY_FILTERS).map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </select>
        <label
          className="row"
          title={expiredOnly ? "Đang lọc Hết hiệu lực nên luôn hiện tài liệu hết hiệu lực" : undefined}
        >
          <input
            type="checkbox"
            checked={showExpired}
            disabled={expiredOnly}
            onChange={(e) => update("include_expired", e.target.checked ? "" : "0")}
          />
          Hiện tài liệu hết hiệu lực
        </label>
        <Link className="btn" to="/search">
          Tìm trong nội dung
        </Link>
      </div>
      <ErrorBox error={list.error} />
      {badRange ? (
        <EmptyState>
          Không hiển thị tài liệu vì khoảng thời gian không hợp lệ. Chọn lại ngày ở bộ lọc phía trên.
        </EmptyState>
      ) : list.isPending ? (
        <Loading />
      ) : list.data && list.data.items.length === 0 ? (
        <EmptyState icon={sharedWithMe ? Share2 : undefined}>
          {sharedWithMe && workflow
            ? "Chưa có tài liệu nào được người khác chia sẻ với bạn."
            : "Chưa có tài liệu nào phù hợp."}
        </EmptyState>
      ) : (
        list.data && (
          <>
            <table className="table">
              <thead>
                <tr>
                  <th>Tài liệu</th>
                  <th>Danh mục</th>
                  <th className="col-optional">Người tải</th>
                  <th>Trang</th>
                  <th>OCR</th>
                  {workflow && <th>Duyệt</th>}
                  <th>Hiệu lực</th>
                  <th>Ngày tạo</th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((d) => (
                  <tr key={d.id}>
                    <td>
                      <Link className={s.title} to={`/documents/${d.id}`}>
                        <DocTitle title={d.title} />
                      </Link>
                      {workflow && d.approval_status === "published" && <ShareModeBadge mode={d.share_mode} compact />}
                      <div className="muted clamp-1" title={d.file_name}>
                        {d.file_type} · {d.file_name}
                      </div>
                    </td>
                    <td>{d.category.name}</td>
                    <td className="col-optional">{d.owner?.full_name ?? "—"}</td>
                    <td>
                      {d.total_pages}
                      {d.needs_review_pages > 0 && (
                        <>
                          {" "}
                          <Badge tone="warn">{d.needs_review_pages} cần xem lại</Badge>
                        </>
                      )}
                    </td>
                    <td>
                      <JobBadge status={d.job_status} />
                    </td>
                    {workflow && (
                      <td>
                        <ApprovalBadge status={d.approval_status} />
                        <DocumentMarks marks={d.marks} />
                      </td>
                    )}
                    <td>
                      <ValidityBadge
                        status={d.validity_status}
                        validUntil={d.valid_until}
                        expiresInDays={d.expires_in_days}
                      />
                    </td>
                    <td>{formatDateTime(d.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination
              page={list.data.page}
              pageSize={size}
              total={list.data.total}
              onChange={(p) => update("page", String(p))}
              onPageSizeChange={(n) => update("page_size", String(n))}
            />
          </>
        )
      )}
    </div>
  );
}
