import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, History, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { api } from "@/shared/api/client";
import type { DocumentOut, Paged, TrashEntry } from "@/shared/api/types";
import { DocTitle, shortTitle } from "@/shared/components/DocTitle";
import { Badge, EmptyState, ErrorBox, Loading, Modal, PageHeader, Pagination } from "@/shared/components/ui";
import { formatDateTime } from "@/shared/lib/format";
import { DEFAULT_PAGE_SIZE } from "@/shared/lib/pageSize";
import { can } from "@/shared/lib/permissions";
import { useSession } from "@/shared/session";

import { documentKeys, useDocuments, useEmptyTrash, usePurgeDocument, useRestoreDocument } from "./api";

/** UC-05b (FR-07, D-05) + v0.21: tài liệu còn hạn khôi phục, và nhật ký tài liệu đã xóa vĩnh viễn (quá hạn hoặc Admin
 *  "Xóa ngay" trước hạn). Admin "Dọn sạch thùng rác" xóa nhật ký và tài liệu đã quá hạn, giữ tài liệu còn hạn. */
export function TrashPage() {
  const [page, setPage] = useState(1);
  const [size, setSize] = useState<number>(DEFAULT_PAGE_SIZE);
  const [logPage, setLogPage] = useState(1);
  const [logSize, setLogSize] = useState<number>(DEFAULT_PAGE_SIZE);
  const list = useDocuments({ page, page_size: size, lifecycle_status: "deleted" });
  const entries = useQuery({
    queryKey: [...documentKeys.all, "trash-entries", logPage, logSize],
    queryFn: () =>
      api<Paged<TrashEntry>>("/api/documents/trash/entries", { query: { page: logPage, page_size: logSize } }),
  });
  const restore = useRestoreDocument();
  const purge = usePurgeDocument();
  const empty = useEmptyTrash();
  const [now] = useState(() => Date.now());
  const { session } = useSession();
  const isAdmin = session?.roles.includes("ADMIN") ?? false;
  const [confirm, setConfirm] = useState<DocumentOut | "all" | null>(null);
  const logTotal = entries.data?.total ?? 0;
  const expiredCount = (list.data?.items ?? []).filter(
    (d) => d.restore_deadline && new Date(d.restore_deadline).getTime() < now,
  ).length;
  const doConfirm = () => {
    if (confirm === "all") empty.mutate(undefined, { onSuccess: () => setConfirm(null) });
    else if (confirm) purge.mutate(confirm.id, { onSuccess: () => setConfirm(null) });
  };

  return (
    <div className="stack">
      <PageHeader
        icon={Trash2}
        title="Thùng rác"
        subtitle="Tài liệu đã xóa còn hạn khôi phục, hết hạn hệ thống xóa vĩnh viễn"
        actions={
          <>
            {isAdmin && (logTotal > 0 || expiredCount > 0) && (
              <button className="btn btn-danger" onClick={() => setConfirm("all")} disabled={empty.isPending}>
                <Trash2 size={14} aria-hidden /> Dọn sạch thùng rác
              </button>
            )}
            <Link className="btn" to="/documents">
              <ArrowLeft size={14} aria-hidden /> Danh sách tài liệu
            </Link>
          </>
        }
      />
      <ErrorBox error={list.error ?? entries.error ?? restore.error} />
      {empty.isSuccess && !confirm && (
        <p className="muted" role="status">
          Đã dọn {empty.data.cleared} dòng nhật ký
          {empty.data.purged_expired > 0 && ` và xóa vĩnh viễn ${empty.data.purged_expired} tài liệu đã quá hạn`}; tài
          liệu còn hạn khôi phục được giữ nguyên.
        </p>
      )}

      <section>
        <h2>Chờ khôi phục</h2>
        <p className="muted" style={{ marginTop: 0 }}>
          Tài liệu khôi phục trở về trạng thái Nháp, cần gửi duyệt lại.
        </p>
        {list.isPending ? (
          <Loading />
        ) : !list.data?.items.length ? (
          <EmptyState>Không có tài liệu nào chờ khôi phục.</EmptyState>
        ) : (
          <>
            <table className="table">
              <thead>
                <tr>
                  <th>Tài liệu</th>
                  <th>Danh mục</th>
                  <th>Đã xóa lúc</th>
                  <th>Hạn khôi phục</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((d) => {
                  const expired = d.restore_deadline ? new Date(d.restore_deadline).getTime() < now : false;
                  return (
                    <tr key={d.id}>
                      <td>
                        <DocTitle title={d.title} />
                      </td>
                      <td>{d.category.name}</td>
                      <td>{formatDateTime(d.deleted_at)}</td>
                      <td style={expired ? { color: "var(--c-danger)" } : undefined}>
                        {formatDateTime(d.restore_deadline)}
                        {expired && " (đã quá hạn, chờ hệ thống xóa)"}
                      </td>
                      <td>
                        <div className="row" style={{ flexWrap: "nowrap", justifyContent: "flex-end" }}>
                          {can(d, "restore") && !expired && (
                            <button
                              className="btn btn-sm"
                              onClick={() => restore.mutate(d.id)}
                              disabled={restore.isPending}
                            >
                              Khôi phục
                            </button>
                          )}
                          {isAdmin && (
                            <button className="btn btn-sm btn-danger" onClick={() => setConfirm(d)}>
                              Xóa ngay
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <Pagination
              page={page}
              pageSize={size}
              total={list.data.total}
              onChange={setPage}
              onPageSizeChange={(n) => {
                setSize(n);
                setPage(1);
              }}
            />
          </>
        )}
      </section>

      <section>
        <h2 style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <History size={18} aria-hidden /> Nhật ký tài liệu đã xóa vĩnh viễn
        </h2>
        <p className="muted" style={{ marginTop: 0 }}>
          Tài liệu đã xóa vĩnh viễn, không thể khôi phục
        </p>
        {entries.isPending ? (
          <Loading />
        ) : !entries.data?.items.length ? (
          <EmptyState>Chưa có tài liệu nào bị xóa vĩnh viễn.</EmptyState>
        ) : (
          <>
            <table className="table">
              <thead>
                <tr>
                  <th>Tài liệu</th>
                  <th>Danh mục</th>
                  <th>Đã xóa lúc</th>
                  <th>Trạng thái</th>
                  <th>Xóa vĩnh viễn lúc</th>
                </tr>
              </thead>
              <tbody>
                {entries.data.items.map((e) => (
                  <tr key={e.id}>
                    <td>
                      <DocTitle title={e.title} />
                    </td>
                    <td>{e.category_name ?? "—"}</td>
                    <td>{formatDateTime(e.deleted_at)}</td>
                    <td>
                      {e.reason === "manual" ? (
                        <span title={e.purged_by ? `Xóa bởi ${e.purged_by}` : undefined}>
                          <Badge tone="danger">Đã xóa vĩnh viễn trước hạn khôi phục</Badge>
                        </span>
                      ) : (
                        <Badge>Đã quá hạn khôi phục</Badge>
                      )}
                    </td>
                    <td>
                      {formatDateTime(e.purged_at)}
                      {e.reason === "manual" && e.purged_by && <div className="muted">bởi {e.purged_by}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination
              page={logPage}
              pageSize={logSize}
              total={entries.data.total}
              onChange={setLogPage}
              onPageSizeChange={(n) => {
                setLogSize(n);
                setLogPage(1);
              }}
            />
          </>
        )}
      </section>

      {confirm && (
        <Modal
          title={confirm === "all" ? "Dọn sạch thùng rác" : "Xóa ngay tài liệu"}
          onClose={() => setConfirm(null)}
          closeLabel="Hủy"
          actions={
            <button className="btn btn-danger" onClick={doConfirm} disabled={purge.isPending || empty.isPending}>
              {purge.isPending || empty.isPending ? "Đang xóa..." : confirm === "all" ? "Dọn sạch" : "Xóa ngay"}
            </button>
          }
        >
          <div className="stack">
            {confirm === "all" ? (
              <p style={{ margin: 0 }}>
                Xóa toàn bộ <strong>nhật ký tài liệu đã xóa vĩnh viễn</strong>
                {expiredCount > 0 && " và các tài liệu đã quá hạn khôi phục còn trong thùng rác"}.{" "}
                <strong>Tài liệu còn hạn khôi phục được giữ nguyên.</strong>
              </p>
            ) : (
              <>
                <p style={{ margin: 0 }}>
                  Xóa vĩnh viễn <strong>{shortTitle(confirm.title)}</strong> ngay bây giờ, trước hạn khôi phục?
                </p>
                <p className="muted" style={{ margin: 0 }}>
                  Tài liệu, ảnh trang, kết quả OCR và lịch sử của tài liệu bị xóa hẳn, không khôi phục được. Trong thùng
                  rác chỉ còn dòng nhật ký "Đã xóa vĩnh viễn trước hạn khôi phục".
                </p>
              </>
            )}
            <ErrorBox error={confirm === "all" ? empty.error : purge.error} />
          </div>
        </Modal>
      )}
    </div>
  );
}
