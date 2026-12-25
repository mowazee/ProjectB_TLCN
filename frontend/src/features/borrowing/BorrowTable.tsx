import { useState } from "react";
import { Link } from "react-router";

import type { Borrow } from "@/shared/api/types";
import { DocTitle } from "@/shared/components/DocTitle";
import { Badge, ConfirmDialog, ErrorBox, Field, Modal } from "@/shared/components/ui";
import { formatDate, formatDateTime } from "@/shared/lib/format";
import { REASON_MIN } from "@/shared/lib/validity";
import { useSession } from "@/shared/session";

import { useBorrowMutations } from "./api";

/** v0.23: lịch sử xử lý phiếu mượn - ai duyệt/từ chối, ai xác nhận trả, lúc nào (phiếu cũ có thể thiếu thời điểm). */
function BorrowTimeline({ b }: { b: Borrow }) {
  const at = (iso?: string | null) => (iso ? ` · ${formatDateTime(iso)}` : "");
  const lines: string[] = [`Gửi yêu cầu${at(b.created_at)}`];
  if (b.status === "rejected") {
    lines.push(
      b.approver_name ? `Từ chối bởi ${b.approver_name}${at(b.decided_at)}` : `Từ chối tự động${at(b.decided_at)}`,
    );
  } else if (b.approver_name && (b.status === "approved" || b.status === "returned")) {
    lines.push(`Duyệt bởi ${b.approver_name}${at(b.decided_at)}`);
  }
  if (b.status === "returned") {
    lines.push(
      b.returned_by_name
        ? `Đã trả · xác nhận bởi ${b.returned_by_name}${at(b.returned_at)}`
        : `Đã trả${at(b.returned_at)}`,
    );
  }
  return (
    <ul className="muted" style={{ margin: "4px 0 0", paddingLeft: 16, fontSize: 13 }}>
      {lines.map((l) => (
        <li key={l}>{l}</li>
      ))}
      {b.status === "rejected" && b.reject_reason && <li className="break-any">Lý do: {b.reject_reason}</li>}
    </ul>
  );
}

const STATUS: Record<string, [string, "info" | "ok" | "danger" | "neutral"]> = {
  pending: ["Chờ duyệt", "info"],
  approved: ["Đang mượn", "ok"],
  rejected: ["Từ chối", "danger"],
  returned: ["Đã trả", "neutral"],
};

export function BorrowTable({ items, showDocument = true }: { items: Borrow[]; showDocument?: boolean }) {
  const { hasRole } = useSession();
  const { act } = useBorrowMutations();
  const decider = hasRole("APPROVER");
  const [rejecting, setRejecting] = useState<Borrow | null>(null); // v0.22: từ chối bắt buộc lý do
  const [reason, setReason] = useState("");
  const [returning, setReturning] = useState<Borrow | null>(null); // BUG-27: hỏi xác nhận trước khi ghi nhận trả
  const closeReject = () => {
    setRejecting(null);
    setReason("");
    act.reset();
  };
  return (
    <>
      {!rejecting && !returning && <ErrorBox error={act.error} />}
      <table className="table">
        <thead>
          <tr>
            {showDocument && <th>Hồ sơ</th>}
            <th>Người mượn</th>
            <th>Thời gian</th>
            <th>Mục đích</th>
            <th>Trạng thái</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {items.map((b) => {
            const [label, tone] = STATUS[b.status] ?? [b.status, "neutral"];
            return (
              <tr key={b.id}>
                {showDocument && (
                  <td>
                    <Link to={`/documents/${b.document_id}`}>
                      <DocTitle title={b.document_title} />
                    </Link>
                    <div className="muted">{b.storage_location ?? ""}</div>
                  </td>
                )}
                <td>{b.requester_name ?? "—"}</td>
                <td>
                  {formatDate(b.from_date)} – {formatDate(b.to_date)}
                </td>
                <td className="break-any">{b.purpose ?? ""}</td>
                <td>
                  <Badge tone={tone}>{label}</Badge> {b.is_overdue && <Badge tone="danger">Quá hạn</Badge>}
                  <BorrowTimeline b={b} />
                </td>
                <td>
                  <div className="row">
                    {decider && b.status === "pending" && (
                      <>
                        <button
                          className="btn btn-sm btn-primary"
                          disabled={act.isPending}
                          onClick={() => act.mutate({ id: b.id, action: "approve" })}
                        >
                          Duyệt
                        </button>
                        <button
                          className="btn btn-sm btn-danger"
                          disabled={act.isPending}
                          onClick={() => setRejecting(b)}
                        >
                          Từ chối
                        </button>
                      </>
                    )}
                    {decider && b.status === "approved" && (
                      <button className="btn btn-sm" disabled={act.isPending} onClick={() => setReturning(b)}>
                        Ghi nhận trả
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {returning && (
        <ConfirmDialog
          title="Ghi nhận trả hồ sơ"
          confirmLabel="Xác nhận đã trả"
          busy={act.isPending}
          error={act.error}
          onCancel={() => {
            setReturning(null);
            act.reset();
          }}
          onConfirm={() => act.mutate({ id: returning.id, action: "return" }, { onSuccess: () => setReturning(null) })}
        >
          <p className="break-any">
            Xác nhận <strong>{returning.requester_name ?? "người mượn"}</strong> đã trả bản cứng hồ sơ “
            <DocTitle title={returning.document_title} />” ({formatDate(returning.from_date)} –{" "}
            {formatDate(returning.to_date)})?
          </p>
          <p className="muted">Sau khi xác nhận, phiếu chuyển sang Đã trả và không hoàn tác được.</p>
        </ConfirmDialog>
      )}
      {rejecting && (
        <Modal
          title={`Từ chối cho mượn: ${rejecting.document_title ?? ""}`}
          onClose={closeReject}
          actions={
            <button
              className="btn btn-danger"
              disabled={reason.trim().length < REASON_MIN || act.isPending}
              onClick={() =>
                act.mutate({ id: rejecting.id, action: "reject", reason: reason.trim() }, { onSuccess: closeReject })
              }
            >
              Từ chối
            </button>
          }
        >
          <ErrorBox error={act.error} />
          <p className="muted">
            Người mượn: {rejecting.requester_name ?? "—"}. Lý do được gửi kèm thông báo và hiện trong danh sách yêu cầu
            mượn.
          </p>
          <Field
            label="Lý do từ chối (bắt buộc)"
            htmlFor="borrow-reason"
            hint={`Tối thiểu ${REASON_MIN} ký tự (${reason.trim().length}/${REASON_MIN})`}
          >
            <textarea
              id="borrow-reason"
              className="textarea"
              rows={3}
              maxLength={1000}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </Field>
        </Modal>
      )}
    </>
  );
}
