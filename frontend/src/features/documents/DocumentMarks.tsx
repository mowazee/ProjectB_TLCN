import type { DocumentOut } from "@/shared/api/types";
import { Badge } from "@/shared/components/ui";

/** v0.23: nhãn chỉ mang ghi chú (đã có badge trạng thái "Bị từ chối") - không hiện thành badge riêng. */
const NOTE_ONLY = new Set(["rejected_reason"]);
const NOTE_PREFIX: Record<string, string> = { rejected_reason: "Lý do", returned_unpublished: "Ghi chú trả lại" };

/** v0.22: nhãn phụ do module bật thêm gắn cho tài liệu (vd. "Trả lại – Hủy xuất bản" kèm ghi chú Kiểm duyệt viên).
 *  Ghi chú hiện ở tooltip; đầy đủ ở tab Lịch sử duyệt. */
export function DocumentMarks({ marks }: { marks: DocumentOut["marks"] }) {
  const shown = marks?.filter((m) => !NOTE_ONLY.has(m.code)) ?? [];
  if (!shown.length) return null;
  return (
    <>
      {shown.map((m) => (
        <span key={m.code}>
          {" "}
          <span title={m.note ? `Ghi chú: ${m.note}` : undefined}>
            <Badge tone="warn">{m.label}</Badge>
          </span>
        </span>
      ))}
    </>
  );
}

/** v0.23: ghi chú của nhãn (lý do từ chối duyệt, ghi chú trả lại) hiện ngay dưới Trạng thái duyệt ở trang chi tiết. */
export function MarkNotes({ marks }: { marks: DocumentOut["marks"] }) {
  const notes = marks?.filter((m) => m.note) ?? [];
  if (!notes.length) return null;
  return (
    <>
      {notes.map((m) => (
        <div
          key={m.code}
          className="break-any"
          style={{ marginTop: 4, fontSize: 13, color: m.code === "rejected_reason" ? "var(--c-danger)" : undefined }}
        >
          {NOTE_PREFIX[m.code] ?? m.label}: {m.note}
        </div>
      ))}
    </>
  );
}
