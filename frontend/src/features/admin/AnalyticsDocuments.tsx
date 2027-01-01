import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link, useLocation } from "react-router";

import { api } from "@/shared/api/client";
import type { DocumentOut, Paged } from "@/shared/api/types";
import { DocTitle } from "@/shared/components/DocTitle";
import { ApprovalBadge, EmptyState, ErrorBox, Loading, Pagination } from "@/shared/components/ui";
import { formatDateTime } from "@/shared/lib/format";
import { useSession } from "@/shared/session";

import s from "./analytics.module.css";

interface Props {
  from: string;
  to: string;
  departmentId: string;
  userId: string;
  departmentNames: Map<number, string>;
  page: number;
  pageSize: number;
  onPage: (page: number) => void;
  onPageSize: (size: number) => void;
}

/** FR-17 (v1.1.0): danh sách tài liệu theo bộ lọc của trang Thống kê (ngày tải lên, phòng ban, người tải lên). */
export function AnalyticsDocuments(p: Props) {
  const workflow = useSession().hasFeature("workflow");
  const { pathname, search } = useLocation();
  const list = useQuery({
    queryKey: ["documents", "analytics", p.from, p.to, p.departmentId, p.userId, p.page, p.pageSize],
    queryFn: () =>
      api<Paged<DocumentOut>>("/api/documents", {
        query: {
          date_from: p.from,
          date_to: p.to,
          department_id: p.departmentId || undefined,
          owner_id: p.userId || undefined,
          page: p.page,
          page_size: p.pageSize,
        },
      }),
    placeholderData: (prev) => prev,
  });
  const csv = new URLSearchParams({ from: p.from, to: p.to });
  if (p.departmentId) csv.set("department_id", p.departmentId);
  if (p.userId) csv.set("user_id", p.userId);
  const total = list.data?.total ?? 0;

  return (
    <section className="card" aria-labelledby="analytics-docs">
      <div className="row">
        <h2 id="analytics-docs" className={`${s.title} grow`}>
          Danh sách tài liệu
        </h2>
        <a className="btn btn-sm" href={`/api/admin/analytics/documents.csv?${csv.toString()}`} download>
          <Download size={14} aria-hidden /> Xuất danh sách
        </a>
      </div>
      <ErrorBox error={list.error} />
      {list.isPending ? (
        <Loading />
      ) : !list.data ? null : !total ? (
        <EmptyState>Không có tài liệu nào phù hợp bộ lọc.</EmptyState>
      ) : (
        <>
          <div className={s.tableWrap}>
            <table className="table">
              <thead>
                <tr>
                  <th>Tài liệu</th>
                  <th>Danh mục</th>
                  <th>Người tải lên</th>
                  <th>Phòng ban</th>
                  <th className={s.num}>Trang</th>
                  {workflow && <th>Duyệt</th>}
                  <th>Ngày tải lên</th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((d) => (
                  <tr key={d.id}>
                    <td>
                      <Link to={`/documents/${d.id}`} state={{ from: pathname + search, fromLabel: "Thống kê" }}>
                        <DocTitle title={d.title} />
                      </Link>
                    </td>
                    <td>{d.category.name}</td>
                    <td>{d.owner?.full_name ?? "—"}</td>
                    <td>{(d.department_id !== null && p.departmentNames.get(d.department_id)) || "—"}</td>
                    <td className={s.num}>{d.total_pages}</td>
                    {workflow && (
                      <td>
                        <ApprovalBadge status={d.approval_status} />
                      </td>
                    )}
                    <td>{formatDateTime(d.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            page={p.page}
            pageSize={p.pageSize}
            total={total}
            onChange={p.onPage}
            onPageSizeChange={p.onPageSize}
          />
        </>
      )}
      <p className="muted" style={{ marginTop: 8, fontSize: 13 }}>
        Tài liệu hiện có (không gồm thùng rác), theo ngày tải lên giờ Việt Nam và phòng ban của tài liệu. Số “Tài liệu
        tải lên” ở trên đếm mọi lượt tải lên kể cả tài liệu đã xóa, theo ngày UTC, nên hai số có thể khác nhau.
      </p>
    </section>
  );
}
