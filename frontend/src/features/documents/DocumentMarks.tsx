import type { DocumentOut } from "@/shared/api/types";
import { Badge } from "@/shared/components/ui";

/** v0.22: nhãn phụ do module bật thêm gắn cho tài liệu (vd. "Trả lại – Hủy xuất bản" kèm ghi chú Kiểm duyệt viên).
 *  Ghi chú hiện ở tooltip; đầy đủ ở tab Lịch sử duyệt. */
export function DocumentMarks({ marks }: { marks: DocumentOut["marks"] }) {
  if (!marks?.length) return null;
  return (
    <>
      {marks.map((m) => (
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
