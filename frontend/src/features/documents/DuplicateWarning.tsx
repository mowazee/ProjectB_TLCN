import { TriangleAlert } from "lucide-react";
import { Link } from "react-router";

import type { Duplicate } from "@/shared/api/types";
import { DocTitle } from "@/shared/components/DocTitle";
import { formatDateTime } from "@/shared/lib/format";

const MATCH_LABEL: Record<string, string> = { file: "trùng nội dung file", title: "trùng tiêu đề" };

/** v0.23: cảnh báo tài liệu có thể trùng trước khi tải lên - chỉ cảnh báo, người dùng vẫn được tải lên. */
export function DuplicateWarning({
  items,
  busy,
  onContinue,
  onCancel,
}: {
  items: Duplicate[];
  busy?: boolean;
  onContinue: () => void;
  onCancel: () => void;
}) {
  return (
    <div
      role="alert"
      className="stack"
      style={{
        gap: 6,
        padding: "10px 12px",
        borderRadius: 8,
        background: "var(--c-warn-soft)",
        borderLeft: "3px solid var(--c-warn)",
      }}
    >
      <strong className="row" style={{ color: "var(--c-warn)" }}>
        <TriangleAlert size={18} aria-hidden />
        Có thể trùng với {items.length} tài liệu đã có
      </strong>
      <ul style={{ margin: 0 }}>
        {items.map((d) => (
          <li key={d.id}>
            <Link to={`/documents/${d.id}`} target="_blank" rel="noopener">
              <DocTitle title={d.title} />
            </Link>{" "}
            <span className="muted">
              ({d.matches.map((m) => MATCH_LABEL[m] ?? m).join(", ")} · tải lên {formatDateTime(d.created_at)})
            </span>
          </li>
        ))}
      </ul>
      <span className="muted">Kiểm tra lại trước khi tải lên để tránh lưu trùng tài liệu.</span>
      <div className="row">
        <button type="button" className="btn btn-primary btn-sm" onClick={onContinue} disabled={busy}>
          Vẫn tải lên
        </button>
        <button type="button" className="btn btn-sm" onClick={onCancel} disabled={busy}>
          Hủy
        </button>
      </div>
    </div>
  );
}
