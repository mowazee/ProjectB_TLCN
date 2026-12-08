import { ArrowLeft, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import type { DocumentOut } from "@/shared/api/types";
import { EmptyState, ErrorBox, Loading, Modal, PageHeader, Pagination } from "@/shared/components/ui";
import { formatDateTime } from "@/shared/lib/format";
import { can } from "@/shared/lib/permissions";
import { useSession } from "@/shared/session";

import { useDocuments, useEmptyTrash, usePurgeDocument, useRestoreDocument } from "./api";

/** UC-05b (FR-07, D-05): tài liệu đã xóa mềm, khôi phục trong hạn; quá hạn hệ thống xóa cứng. */
export function TrashPage() {
  const [page, setPage] = useState(1);
  const list = useDocuments({ page, page_size: 20, lifecycle_status: "deleted" });
  const restore = useRestoreDocument();
  const purge = usePurgeDocument();
  const empty = useEmptyTrash();
  const [now] = useState(() => Date.now());
  // v0.20: Admin xóa vĩnh viễn ngay (một tài liệu) hoặc dọn sạch thùng rác - không khôi phục được
  const { session } = useSession();
  const isAdmin = session?.roles.includes("ADMIN") ?? false;
  const [confirm, setConfirm] = useState<DocumentOut | "all" | null>(null);
  const total = list.data?.total ?? 0;
  const doConfirm = () => {
    if (confirm === "all") empty.mutate(undefined, { onSuccess: () => setConfirm(null) });
    else if (confirm) purge.mutate(confirm.id, { onSuccess: () => setConfirm(null) });
  };

  return (
    <div>
      <PageHeader
        icon={Trash2}
        title="Thùng rác"
        subtitle="Tài liệu đã xóa có thể khôi phục trước hạn; quá hạn sẽ bị xóa vĩnh viễn (vẫn giữ nhật ký)."
        actions={
          <>
            {isAdmin && total > 0 && (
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
      <ErrorBox error={list.error ?? restore.error} />
      {empty.isSuccess && !confirm && (
        <p className="muted" role="status">
          Đã xóa vĩnh viễn {empty.data.purged} tài liệu
          {empty.data.skipped > 0 && `; ${empty.data.skipped} tài liệu còn đang xử lý, thử lại sau`}.
        </p>
      )}
      {list.isPending ? (
        <Loading />
      ) : !list.data?.items.length ? (
        <EmptyState>Thùng rác trống.</EmptyState>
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
                    <td>{d.title}</td>
                    <td>{d.category.name}</td>
                    <td>{formatDateTime(d.deleted_at)}</td>
                    <td style={expired ? { color: "var(--c-danger)" } : undefined}>
                      {formatDateTime(d.restore_deadline)}
                      {expired && " (đã quá hạn)"}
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
                            Xóa vĩnh viễn
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <Pagination page={page} pageSize={list.data.page_size} total={list.data.total} onChange={setPage} />
        </>
      )}
      {confirm && (
        <Modal
          title={confirm === "all" ? "Dọn sạch thùng rác" : "Xóa vĩnh viễn tài liệu"}
          onClose={() => setConfirm(null)}
          closeLabel="Hủy"
          actions={
            <button className="btn btn-danger" onClick={doConfirm} disabled={purge.isPending || empty.isPending}>
              {purge.isPending || empty.isPending ? "Đang xóa..." : "Xóa vĩnh viễn"}
            </button>
          }
        >
          <div className="stack">
            <p style={{ margin: 0 }}>
              {confirm === "all" ? (
                <>
                  Xóa vĩnh viễn <strong>tất cả {total} tài liệu</strong> trong thùng rác ngay bây giờ?
                </>
              ) : (
                <>
                  Xóa vĩnh viễn <strong>{confirm.title}</strong> ngay bây giờ?
                </>
              )}
            </p>
            <p className="muted" style={{ margin: 0 }}>
              Tài liệu, ảnh trang, kết quả OCR và lịch sử của tài liệu bị xóa hẳn, không khôi phục được. Hệ thống chỉ
              ghi lại ai đã xóa vĩnh viễn tài liệu nào.
            </p>
            <ErrorBox error={confirm === "all" ? empty.error : purge.error} />
          </div>
        </Modal>
      )}
    </div>
  );
}
