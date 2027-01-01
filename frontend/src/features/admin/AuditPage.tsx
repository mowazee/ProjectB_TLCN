import { ScrollText } from "lucide-react";
import { Fragment, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { DateInput } from "@/shared/components/DateInput";
import { DocTitle } from "@/shared/components/DocTitle";
import { Badge, EmptyState, ErrorBox, Field, Loading, PageHeader, Pagination } from "@/shared/components/ui";
import { useDebounce } from "@/shared/hooks/useDebounce";
import { useUrlFilters } from "@/shared/hooks/useUrlFilters";
import { formatDateTime, localIsoDate } from "@/shared/lib/format";
import { parsePageSize } from "@/shared/lib/pageSize";
import { SlotList, useSlots } from "@/shared/slots";

import { useAudit } from "./api";
import { AuditDetail } from "./AuditDetail";
import { AUDIT_ACTION_LABELS, auditActionLabel, auditEntityLabel } from "./auditLabels";

const ACTION_OPTIONS = Object.entries(AUDIT_ACTION_LABELS)
  .filter(([code]) => code !== "retry" && code !== "cancel") // trùng nghĩa với retry_job / cancel_job
  .sort((a, b) => a[1].localeCompare(b[1], "vi"));

const DEFAULT_DAYS = 30;
/** Ngày đầu của 30 ngày gần nhất (tính cả hôm nay). */
const recentFrom = () => {
  const d = new Date();
  d.setDate(d.getDate() - (DEFAULT_DAYS - 1));
  return localIsoDate(d);
};

/** UC-08 (FR-08): chỉ Admin; lọc theo ngày, hành động (gần đúng), tên người dùng, tên tài liệu; log chỉ đọc (P2-09 rollback cắm vào slot). */
export function AuditPage() {
  // Bộ lọc ban đầu lấy từ URL: vd. /admin/audit?user_id=… từ trang Người dùng/Nhóm quyền (FR-01). Ô nhập dùng tên
  // (người dùng, tài liệu) và tìm gần đúng - người dùng không cần biết ID (v0.15).
  // BUG-61: bộ lọc lưu trên URL - F5 / Back không mất
  const [params, setParams] = useSearchParams();
  // v1.1.0: mặc định 30 ngày gần nhất (điền sẵn Từ ngày). Mở nhật ký của một người / tài liệu cụ thể: hiện toàn bộ
  const defaultFrom = params.get("user_id") || params.get("document_id") ? "" : recentFrom();
  const [urlFilters, setUrl] = useUrlFilters({
    date_from: defaultFrom,
    date_to: "",
    action: "",
    user: "",
    document: "",
    page: "1",
    page_size: "20",
  });
  // Chỉ chọn Đến ngày cũ hơn mốc 30 ngày: bỏ Từ ngày điền sẵn, không báo khoảng ngày sai
  const beforeDefault = !params.has("date_from") && !!urlFilters.date_to && urlFilters.date_to < urlFilters.date_from;
  const filters = beforeDefault ? { ...urlFilters, date_from: "" } : urlFilters;
  const size = parsePageSize(filters.page_size);
  const recentOnly = !!defaultFrom && filters.date_from === defaultFrom && !filters.date_to;
  const userId = params.get("user_id") ?? "";
  const documentId = params.get("document_id") ?? "";
  const action = useDebounce(filters.action.trim());
  const user = useDebounce(filters.user.trim());
  const document = useDebounce(filters.document.trim());
  const page = Math.max(1, Number(filters.page) || 1);
  const setPage = (p: number) => setUrl({ page: String(p) });
  const [open, setOpen] = useState<number | null>(null);
  // BUG-12: Từ ngày sau Đến ngày -> báo lỗi, không gọi máy chủ (trước đây chỉ hiện "Không có bản ghi")
  const badRange = !!filters.date_from && !!filters.date_to && filters.date_from > filters.date_to;
  const audit = useAudit(
    {
      page,
      page_size: size,
      date_from: filters.date_from,
      date_to: filters.date_to,
      action,
      user,
      document,
      user_id: userId,
      document_id: documentId,
    },
    !badRange,
  );
  const { auditRowActions } = useSlots();
  const set = (k: keyof typeof filters, v: string) => setUrl({ [k]: v, page: "1" });
  const clearLinked = () => {
    const next = new URLSearchParams(params);
    for (const k of ["user_id", "user_name", "document_id", "document_title", "page"]) next.delete(k);
    setParams(next, { replace: true });
  };
  // BUG-65: tên người dùng / tài liệu đang lọc (trang trước truyền kèm; thiếu thì lấy từ bản ghi đầu tiên)
  const first = audit.data?.items[0];
  const linkedName = userId
    ? (params.get("user_name") ?? (first?.user_id === userId ? first?.user_name : null))
    : (params.get("document_title") ?? (first?.document_id === documentId ? first?.document_title : null));

  return (
    <div>
      <PageHeader
        icon={ScrollText}
        title="Nhật ký hệ thống"
        subtitle="Nhật ký chỉ ghi thêm, không sửa/xóa từ giao diện."
      />
      <div
        className="card"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
          gap: 12,
          alignItems: "end",
          marginBottom: 12,
        }}
      >
        <Field label="Từ ngày" htmlFor="af-from">
          <DateInput id="af-from" value={filters.date_from} onChange={(v) => set("date_from", v)} />
        </Field>
        <Field label="Đến ngày" htmlFor="af-to">
          <DateInput id="af-to" value={filters.date_to} onChange={(v) => set("date_to", v)} />
        </Field>
        <Field label="Hành động" htmlFor="af-action">
          {/* BUG-33: chọn theo tên tiếng Việt thay vì gõ mã tiếng Anh */}
          <select
            id="af-action"
            className="select"
            value={filters.action}
            onChange={(e) => set("action", e.target.value)}
          >
            <option value="">Mọi hành động</option>
            {filters.action && !AUDIT_ACTION_LABELS[filters.action] && (
              <option value={filters.action}>{filters.action}</option>
            )}
            {ACTION_OPTIONS.map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Người dùng" htmlFor="af-user">
          <input
            id="af-user"
            className="input"
            placeholder="Tên đăng nhập hoặc họ tên"
            value={filters.user}
            onChange={(e) => set("user", e.target.value)}
          />
        </Field>
        <Field label="Tài liệu" htmlFor="af-doc">
          <input
            id="af-doc"
            className="input"
            placeholder="Tên tài liệu"
            value={filters.document}
            onChange={(e) => set("document", e.target.value)}
          />
        </Field>
      </div>
      {recentOnly && (
        <p className="muted" style={{ marginBottom: 12 }}>
          Đang hiện nhật ký {DEFAULT_DAYS} ngày gần nhất. Xem nhật ký cũ hơn: đổi Từ ngày, Đến ngày.
        </p>
      )}
      {(userId || documentId) && (
        <p className="row muted" style={{ marginBottom: 12 }}>
          {linkedName ? (
            <span className="break-any">
              Đang lọc theo {userId ? "người dùng" : "tài liệu"}: <strong>{linkedName}</strong>
            </span>
          ) : (
            <>Đang lọc theo {userId ? "người dùng" : "tài liệu"} được chọn từ trang trước.</>
          )}
          <button className="btn btn-sm" onClick={clearLinked}>
            Bỏ lọc
          </button>
        </p>
      )}
      <ErrorBox error={audit.error} />
      {badRange ? (
        <p role="alert" style={{ color: "var(--c-danger)" }}>
          Khoảng ngày không hợp lệ: Từ ngày phải trước hoặc bằng Đến ngày.
        </p>
      ) : audit.isPending ? (
        <Loading />
      ) : !audit.data?.items.length ? (
        <EmptyState>Không có bản ghi.</EmptyState>
      ) : (
        <>
          <table className="table">
            <thead>
              <tr>
                <th>Thời gian</th>
                <th>Người thực hiện</th>
                <th>Hành động</th>
                <th className="col-optional">Đối tượng</th>
                <th>Tên tài liệu</th>
                <th>Kết quả</th>
                <th className="col-optional">IP</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {audit.data.items.map((log) => (
                <Fragment key={log.id}>
                  <tr>
                    <td>{formatDateTime(log.created_at)}</td>
                    <td>{log.user_name ?? <span className="muted">Hệ thống</span>}</td>
                    <td title={log.action}>{auditActionLabel(log.action)}</td>
                    <td className="col-optional">{auditEntityLabel(log.entity_type)}</td>
                    <td>
                      {log.document_id && log.document_title ? (
                        <Link to={`/documents/${log.document_id}`}>
                          <DocTitle title={log.document_title} />
                        </Link>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                    <td>
                      {log.result === "success" ? (
                        <Badge tone="ok">Thành công</Badge>
                      ) : (
                        <Badge tone="danger">Thất bại</Badge>
                      )}
                    </td>
                    <td className="col-optional">{log.ip_address ?? "—"}</td>
                    <td>
                      <div className="row">
                        <button className="btn btn-sm" onClick={() => setOpen(open === log.id ? null : log.id)}>
                          Chi tiết
                        </button>
                        <SlotList items={auditRowActions} props={{ log }} />
                      </div>
                    </td>
                  </tr>
                  {open === log.id && (
                    <tr>
                      <td colSpan={8}>
                        <AuditDetail
                          before={log.state_before as Record<string, unknown> | null}
                          after={log.state_after as Record<string, unknown> | null}
                        />
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
          <Pagination
            page={page}
            pageSize={size}
            total={audit.data.total}
            onChange={setPage}
            onPageSizeChange={(n) => setUrl({ page_size: String(n), page: "1" })}
          />
        </>
      )}
    </div>
  );
}
