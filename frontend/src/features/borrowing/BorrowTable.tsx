import { useState } from "react";
import { Link } from "react-router";

import type { Borrow } from "@/shared/api/types";
import { Badge, ErrorBox, Field, Modal } from "@/shared/components/ui";
import { formatDate } from "@/shared/lib/format";
import { useSession } from "@/shared/session";

import { useBorrowMutations } from "./api";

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
  const closeReject = () => {
    setRejecting(null);
    setReason("");
    act.reset();
  };
  return (
    <>
      {!rejecting && <ErrorBox error={act.error} />}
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
                    <Link to={`/documents/${b.document_id}`}>{b.document_title ?? "—"}</Link>
                    <div className="muted">{b.storage_location ?? ""}</div>
                  </td>
                )}
                <td>{b.requester_name ?? "—"}</td>
                <td>
                  {formatDate(b.from_date)} – {formatDate(b.to_date)}
                </td>
                <td>{b.purpose ?? ""}</td>
                <td>
                  <Badge tone={tone}>{label}</Badge> {b.is_overdue && <Badge tone="danger">Quá hạn</Badge>}
                  {b.approver_name && <div className="muted">bởi {b.approver_name}</div>}
                  {b.status === "rejected" && b.reject_reason && <div className="muted">Lý do: {b.reject_reason}</div>}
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
                      <button
                        className="btn btn-sm"
                        disabled={act.isPending}
                        onClick={() => act.mutate({ id: b.id, action: "return" })}
                      >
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
      {rejecting && (
        <Modal
          title={`Từ chối cho mượn: ${rejecting.document_title ?? ""}`}
          onClose={closeReject}
          actions={
            <button
              className="btn btn-danger"
              disabled={!reason.trim() || act.isPending}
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
          <Field label="Lý do từ chối (bắt buộc)" htmlFor="borrow-reason">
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
