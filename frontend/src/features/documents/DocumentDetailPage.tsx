import { CalendarClock, Download, Lock, PencilLine, Send, Share2, Trash2 } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { JobStatus } from "@/features/jobs";
import { ApiError, isNoAccess } from "@/shared/api/client";
import { shortTitle } from "@/shared/components/DocTitle";
import { NoAccessPage } from "@/shared/components/NoAccessPage";
import type { DocumentOut } from "@/shared/api/types";
import {
  ApprovalBadge,
  ConfirmDialog,
  EmptyState,
  ErrorBox,
  Field,
  Loading,
  Modal,
  PageHeader,
  PageStatusBadge,
  Tabs,
  fieldErrors,
  type TabDef,
} from "@/shared/components/ui";
import { useCategories } from "@/shared/hooks/useCategories";
import { ValidityBadge } from "@/shared/components/validity";
import { formatBytes, formatDateTime } from "@/shared/lib/format";
import { can } from "@/shared/lib/permissions";
import { useSession } from "@/shared/session";
import { SlotList, useSlots } from "@/shared/slots";

import {
  documentKeys,
  fileUrl,
  pageImageUrl,
  useDeleteDocument,
  useDocument,
  usePages,
  useUpdateDocument,
} from "./api";
import { AttachmentsTab } from "./AttachmentsTab";
import { bundleUrl } from "./attachments";
import { BackToList } from "./BackToList";
import { MarkNotes } from "./DocumentMarks";
import s from "./documents.module.css";
import { ExternalShareDialog } from "./sharing/ExternalShareDialog";
import { ShareDialog } from "./sharing/ShareDialog";
import { ShareModeBadge } from "./sharing/ShareModeBadge";
import { ValidityDialog } from "./ValidityDialog";

function EditMetadata({ doc, onClose }: { doc: DocumentOut; onClose: () => void }) {
  const categories = useCategories(true, { selectable: true });
  const update = useUpdateDocument(doc.id);
  const pending = doc.category_source === "pending"; // đang ở "Chưa phân loại": phải chọn danh mục thật
  const errors = fieldErrors(update.error);
  const [title, setTitle] = useState(doc.title);
  // BUG_QL_02: tiêu đề chỉ gồm khoảng trắng bị cắt thành rỗng - báo ngay tại form, không gửi lên máy chủ
  const [titleError, setTitleError] = useState<string | null>(null);
  const [categoryId, setCategoryId] = useState(pending ? "" : String(doc.category.id));
  const [code, setCode] = useState(doc.document_code ?? "");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setTitleError("Tiêu đề không được để trống");
      return;
    }
    update.mutate(
      { title: title.trim(), category_id: Number(categoryId), document_code: code.trim() || null },
      { onSuccess: onClose },
    );
  };
  const currentInactive = !pending && categories.data && !categories.data.some((c) => c.id === doc.category.id);
  return (
    <Modal
      title="Sửa thông tin tài liệu"
      onClose={onClose}
      actions={
        <button className="btn btn-primary" form="edit-doc" type="submit" disabled={update.isPending}>
          Lưu
        </button>
      }
    >
      <form id="edit-doc" className="stack" onSubmit={submit}>
        <ErrorBox error={update.error} />
        <Field label="Tiêu đề" htmlFor="t" error={titleError ?? errors.title} hint={`${title.length}/255 ký tự`}>
          <input
            id="t"
            className="input"
            value={title}
            onChange={(e) => {
              setTitle(e.target.value);
              setTitleError(null);
            }}
            required
            maxLength={255}
          />
        </Field>
        <Field label="Danh mục" htmlFor="c" error={errors.category_id}>
          <select id="c" className="select" value={categoryId} onChange={(e) => setCategoryId(e.target.value)} required>
            {pending && (
              <option value="" disabled>
                — Chọn danh mục —
              </option>
            )}
            {currentInactive && <option value={doc.category.id}>{doc.category.name} (ngừng dùng)</option>}
            {categories.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Số hiệu" htmlFor="code" error={errors.document_code}>
          <input id="code" className="input" value={code} onChange={(e) => setCode(e.target.value)} maxLength={100} />
        </Field>
      </form>
    </Modal>
  );
}

function PagesGrid({ doc }: { doc: DocumentOut }) {
  const pages = usePages(doc.id);
  if (pages.isPending) return <Loading />;
  if (pages.error) return <ErrorBox error={pages.error} />;
  if (!pages.data?.length) return <EmptyState>Chưa có trang nào (đang chờ OCR).</EmptyState>;
  return (
    <div className={s.pages}>
      {pages.data.map((p) => (
        <Link key={p.page_number} className={s.thumb} to={`/documents/${doc.id}/pages/${p.page_number}`}>
          <img src={pageImageUrl(doc.id, p.page_number)} alt={`Trang ${p.page_number}`} loading="lazy" />
          <div className="row">
            <strong>Trang {p.page_number}</strong>
            <PageStatusBadge status={p.ocr_status} />
          </div>
        </Link>
      ))}
    </div>
  );
}

const DELETE_LOCKS: Record<string, string> = {
  pending_review: "Tài liệu đang chờ duyệt: cần từ chối hoặc rút lại trước khi xóa",
  approved: "Tài liệu đang chờ xuất bản: cần trả lại cho người tải lên trước khi xóa",
};

export function DocumentDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const doc = useDocument(id);
  const del = useDeleteDocument();
  const { documentTabs, documentActions } = useSlots();
  const [editing, setEditing] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [external, setExternal] = useState(false); // FR-18
  const [changingValidity, setChangingValidity] = useState(false); // FR-19
  // v0.17: máy chủ báo hồ sơ đang được mượn / có yêu cầu mượn -> hỏi người xóa xác nhận (nội dung từ máy chủ)
  const [borrowConfirm, setBorrowConfirm] = useState<string | null>(null);
  // v0.19: tài liệu đang xuất bản phải Hủy xuất bản trước khi xóa (máy chủ cũng chặn: 409 DOCUMENT_PUBLISHED)
  const [publishedWarning, setPublishedWarning] = useState(false);
  const [confirmTrash, setConfirmTrash] = useState(false); // BUG-35: hộp xác nhận của giao diện, không dùng confirm()
  const { session, hasFeature } = useSession();

  if (doc.isPending) return <Loading />;
  if (isNoAccess(doc.error)) return <NoAccessPage />; // v0.23: không tồn tại / không có quyền xem
  if (doc.error || !doc.data) {
    return (
      <div className="stack">
        <BackToList />
        <ErrorBox error={doc.error} />
      </div>
    );
  }
  const d = doc.data;
  // Người chia sẻ được khi đã xuất bản (chủ sở hữu, Kiểm duyệt viên, Admin) thấy nút Chia sẻ mờ khi chưa xuất bản
  const roles = session?.roles ?? [];
  const sharer = session?.user.id === d.owner?.id || roles.includes("ADMIN") || roles.includes("APPROVER");
  const canShareLater = hasFeature("workflow") && sharer && d.lifecycle_status === "active";
  const lockReason = d.edit_lock_reason ?? null; // D-11: vì sao không sửa được (null nếu sửa được / chỉ đọc)

  const deleteLock =
    hasFeature("workflow") && roles.includes("ADMIN") && !can(d, "delete")
      ? DELETE_LOCKS[d.approval_status]
      : undefined;
  const remove = () => {
    if (d.approval_status === "published" && hasFeature("workflow")) {
      setPublishedWarning(true);
      return;
    }
    setConfirmTrash(true);
  };
  const trash = () =>
    del.mutate(
      { id: d.id },
      {
        onSuccess: () => navigate("/documents"),
        onError: (e) => {
          if (e instanceof ApiError && (e.code === "DOCUMENT_PUBLISHED" || e.code === "DOCUMENT_HAS_BORROWS")) {
            setConfirmTrash(false);
          }
          if (e instanceof ApiError && e.code === "DOCUMENT_PUBLISHED") setPublishedWarning(true);
          if (e instanceof ApiError && e.code === "DOCUMENT_HAS_BORROWS") setBorrowConfirm(e.message);
        },
      },
    );
  const confirmBorrowsAndRemove = () =>
    del.mutate(
      { id: d.id, confirmBorrows: true },
      {
        onSuccess: () => {
          setBorrowConfirm(null);
          navigate("/documents");
        },
      },
    );
  const borrowBlocked =
    del.error instanceof ApiError && ["DOCUMENT_HAS_BORROWS", "DOCUMENT_PUBLISHED"].includes(del.error.code);
  const refresh = () => {
    client.invalidateQueries({ queryKey: documentKeys.detail(d.id) });
    client.invalidateQueries({ queryKey: documentKeys.pages(d.id) });
  };

  const tabs: TabDef[] = [
    { id: "pages", label: `Trang (${d.total_pages})`, render: () => <PagesGrid doc={d} /> },
    { id: "attachments", label: "Tài liệu đi kèm", render: () => <AttachmentsTab document={d} /> },
    ...documentTabs.map((t) => ({
      id: t.id,
      label: t.label,
      render: () => <SlotList items={[t.element]} props={{ document: d }} />,
    })),
  ];

  return (
    <div className="stack">
      <BackToList />
      <PageHeader
        title={<span className="break-any">{d.title}</span>}
        subtitle={
          <>
            {d.category.name} · {d.file_type} · {formatBytes(d.bytes)} · tải lên bởi {d.owner?.full_name ?? "—"} lúc{" "}
            {formatDateTime(d.created_at)}
          </>
        }
        actions={
          <div className={s.actions}>
            <SlotList items={documentActions} props={{ document: d }} />
            {/* FR-13: chủ sở hữu, Kiểm duyệt viên phòng ban, Admin chia sẻ tài liệu đã xuất bản; chưa xuất bản thì nút
                mờ kèm lý do */}
            {d.can_share ? (
              <>
                <button className="btn btn-primary" onClick={() => setSharing(true)}>
                  <Share2 size={16} aria-hidden /> Chia sẻ
                </button>
                <button className="btn" onClick={() => setExternal(true)}>
                  <Send size={16} aria-hidden /> Chia sẻ ra ngoài
                </button>
              </>
            ) : (
              canShareLater && (
                <span title="Chỉ chia sẻ được tài liệu đã xuất bản">
                  <button className="btn" disabled aria-describedby="share-hint">
                    <Share2 size={16} aria-hidden /> Chia sẻ
                  </button>
                  <span id="share-hint" className="sr-only">
                    Chỉ chia sẻ được tài liệu đã xuất bản
                  </span>
                </span>
              )
            )}
            {/* D-08: ai xem được tài liệu thì tải được file gốc (server ghi nhật ký mỗi lượt tải) */}
            <a className="btn" href={fileUrl(d.id)}>
              <Download size={16} aria-hidden /> Tải file gốc
            </a>
            <a className="btn" href={bundleUrl(d.id)} download>
              <Download size={16} aria-hidden /> Tải cả bộ
            </a>
            {/* D-11: sửa theo chủ sở hữu và trạng thái duyệt; không sửa được thì nút mờ kèm lý do */}
            {can(d, "edit") ? (
              <button className="btn" onClick={() => setEditing(true)}>
                <PencilLine size={16} aria-hidden /> Sửa thông tin
              </button>
            ) : (
              lockReason && (
                <span title={lockReason}>
                  <button className="btn" disabled aria-label={`Sửa thông tin - ${lockReason}`}>
                    <PencilLine size={16} aria-hidden /> Sửa thông tin
                  </button>
                </span>
              )
            )}
            {can(d, "validity") && (
              <button className="btn" onClick={() => setChangingValidity(true)}>
                <CalendarClock size={16} aria-hidden /> Đổi hiệu lực
              </button>
            )}
            {/* v1.1.0: chờ duyệt / chờ xuất bản thì không ai xóa được - Admin thấy nút mờ kèm lý do */}
            {deleteLock && (
              <span title={deleteLock}>
                <button className="btn btn-danger" disabled aria-label={`Xóa - ${deleteLock}`}>
                  <Trash2 size={16} aria-hidden /> Xóa
                </button>
              </span>
            )}
            {can(d, "delete") && (
              <button className="btn btn-danger" onClick={remove} disabled={del.isPending}>
                <Trash2 size={16} aria-hidden /> Xóa
              </button>
            )}
          </div>
        }
      />
      {!borrowBlocked && !confirmTrash && <ErrorBox error={del.error} />}
      {confirmTrash && (
        <ConfirmDialog
          title="Chuyển vào thùng rác"
          confirmLabel={del.isPending ? "Đang xóa..." : "Chuyển vào thùng rác"}
          danger
          busy={del.isPending}
          error={borrowBlocked ? null : del.error}
          onConfirm={trash}
          onCancel={() => {
            setConfirmTrash(false);
            del.reset();
          }}
        >
          <p className="break-any" style={{ margin: 0 }}>
            Chuyển <strong>{shortTitle(d.title)}</strong> vào thùng rác? Có thể khôi phục trong thời hạn lưu thùng rác;
            tài liệu khôi phục trở về trạng thái Nháp.
          </p>
        </ConfirmDialog>
      )}
      {publishedWarning && (
        <Modal
          title="Không xóa được tài liệu đã xuất bản"
          onClose={() => setPublishedWarning(false)}
          closeLabel="Đã hiểu"
        >
          <div className="stack">
            <p style={{ margin: 0 }}>
              Tài liệu <strong>{shortTitle(d.title)}</strong> đang được xuất bản: người trong phạm vi chia sẻ đang xem
              được tài liệu này.
            </p>
            <p style={{ margin: 0 }}>
              Hãy bấm <strong>Hủy xuất bản</strong> trước (Kiểm duyệt viên phòng ban hoặc Quản trị viên), sau đó mới xóa
              được.
            </p>
          </div>
        </Modal>
      )}
      {borrowConfirm && (
        <Modal
          title="Xác nhận trạng thái mượn hồ sơ"
          onClose={() => setBorrowConfirm(null)}
          closeLabel="Hủy"
          actions={
            <button className="btn btn-danger" onClick={confirmBorrowsAndRemove} disabled={del.isPending}>
              <Trash2 size={16} aria-hidden /> {del.isPending ? "Đang xóa..." : "Xác nhận và xóa"}
            </button>
          }
        >
          <div className="stack">
            {borrowConfirm.split("\n").map((line) => (
              <p key={line} style={{ margin: 0 }}>
                {line}
              </p>
            ))}
            {!borrowBlocked && <ErrorBox error={del.error} />}
          </div>
        </Modal>
      )}
      {d.validity_status === "expired" && (
        <p className={s.lockNote} role="note">
          <CalendarClock size={15} aria-hidden /> Tài liệu đã hết hiệu lực
          {d.valid_until ? ` từ sau ngày ${d.valid_until.split("-").reverse().join("/")}` : ""}.
        </p>
      )}
      {lockReason && (
        <p className={s.lockNote} role="note">
          <Lock size={15} aria-hidden /> {lockReason}
        </p>
      )}
      <div className="card">
        <dl className={s.meta}>
          <div>
            <dt>Số hiệu</dt>
            <dd>{d.document_code ?? "—"}</dd>
          </div>
          <div>
            <dt>Hiệu lực</dt>
            <dd>
              <ValidityBadge status={d.validity_status} validUntil={d.valid_until} expiresInDays={d.expires_in_days} />
            </dd>
          </div>
          <div>
            <dt>Trạng thái duyệt</dt>
            <dd>
              <ApprovalBadge status={d.approval_status} />
              <MarkNotes marks={d.marks} />
            </dd>
          </div>
          {hasFeature("workflow") && (
            <div>
              <dt>Chia sẻ</dt>
              <dd>
                {d.approval_status === "published" ? (
                  <ShareModeBadge mode={d.share_mode} />
                ) : (
                  <span className="muted">Áp dụng khi xuất bản</span>
                )}
              </dd>
            </div>
          )}
          <div>
            <dt>Số trang</dt>
            <dd>
              {d.total_pages}
              {d.needs_review_pages > 0 && ` (${d.needs_review_pages} cần xem lại)`}
            </dd>
          </div>
          <div>
            <dt>Cập nhật</dt>
            <dd>{formatDateTime(d.updated_at)}</dd>
          </div>
        </dl>
        {d.job_id && (
          <div style={{ marginTop: 12 }}>
            <JobStatus
              jobId={d.job_id}
              canRetry={can(d, "reprocess")}
              canCancel={can(d, "cancel_job")}
              onDone={refresh}
            />
          </div>
        )}
      </div>
      <div className="card">
        <Tabs tabs={tabs} />
      </div>
      {editing && <EditMetadata doc={d} onClose={() => setEditing(false)} />}
      {sharing && <ShareDialog doc={d} onClose={() => setSharing(false)} />}
      {external && <ExternalShareDialog doc={d} onClose={() => setExternal(false)} />}
      {changingValidity && <ValidityDialog doc={d} onClose={() => setChangingValidity(false)} />}
    </div>
  );
}
