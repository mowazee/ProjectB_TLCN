import { ClipboardList, Download, FolderUp } from "lucide-react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { POLL_MS } from "@/features/jobs";
import { api, isNoAccess } from "@/shared/api/client";
import { DocTitle } from "@/shared/components/DocTitle";
import { NoAccessPage } from "@/shared/components/NoAccessPage";
import type { ImportAccepted, ImportReport } from "@/shared/api/types";
import { CategoryModePicker, type CategoryMode } from "@/shared/components/CategoryModePicker";
import {
  Badge,
  ErrorBox,
  Field,
  JobBadge,
  Loading,
  PageHeader,
  ProgressBar,
  fieldErrors,
} from "@/shared/components/ui";
import { useCategories } from "@/shared/hooks/useCategories";
import { formatDateTime } from "@/shared/lib/format";
import { useSession } from "@/shared/session";
import { SlotList, useSlots } from "@/shared/slots";

const RECENT_KEY = "imports.recent";

function recent(): string[] {
  try {
    return JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as string[];
  } catch {
    return [];
  }
}

function remember(jobId: string) {
  try {
    localStorage.setItem(RECENT_KEY, JSON.stringify([jobId, ...recent().filter((x) => x !== jobId)].slice(0, 10)));
  } catch {
    /* localStorage chỉ là tiện ích, có thể bị chặn */
  }
}

const AUTO_HINT =
  "Mỗi file vào “Chưa phân loại”, hệ thống tự chọn danh mục sau khi OCR xong. Kết quả từng file xem ở báo cáo lô.";

/** UC-23 (P2-08, v0.14): tải các file + manifest.csv (hoặc ZIP chứa manifest.csv ở gốc) + cách gán danh mục -> job
 *  BULK_IMPORT. Chỉ file khai báo trong manifest.csv được nhập. */
export function ImportPage() {
  const categories = useCategories(true, { selectable: true });
  const { hasFeature } = useSession();
  const canAuto = hasFeature("classification"); // Danh mục gợi ý cần P2-05
  const [mode, setMode] = useState<CategoryMode>("auto");
  const categoryMode: CategoryMode = canAuto ? mode : "user";
  const { uploadFields } = useSlots();
  const navigate = useNavigate();
  const [count, setCount] = useState(0);
  const start = useMutation({
    mutationFn: (form: FormData) => api<ImportAccepted>("/api/imports", { form }),
    onSuccess: (r) => {
      remember(r.job_id);
      navigate(`/imports/${r.job_id}`);
    },
  });
  const errors = fieldErrors(start.error);
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    form.set("category_mode", categoryMode);
    start.mutate(form);
  };
  const history = recent();

  return (
    <div style={{ maxWidth: 720 }}>
      <PageHeader
        icon={FolderUp}
        title="Nhập hàng loạt"
        subtitle="Mỗi file được kiểm tra như khi tải lên từng file; file lỗi không làm hỏng cả lô."
      />
      <form className="card stack" onSubmit={submit}>
        <ErrorBox error={start.error} />
        <Field
          label="Các file kèm manifest.csv, hoặc một file ZIP"
          htmlFor="files"
          error={errors.files}
          hint={count ? `${count} file đã chọn` : undefined}
        >
          <input
            id="files"
            name="files"
            type="file"
            multiple
            required
            onChange={(e) => setCount(e.target.files?.length ?? 0)}
          />
        </Field>
        {canAuto && (
          <Field label="Danh mục" error={errors.category_mode}>
            <CategoryModePicker
              value={mode}
              onChange={setMode}
              hints={{ auto: AUTO_HINT, user: "Một danh mục cho cả lô." }}
            />
          </Field>
        )}
        {categoryMode === "user" && (
          <Field label={canAuto ? "Chọn danh mục" : "Danh mục"} htmlFor="cat" error={errors.category_id}>
            <select id="cat" name="category_id" className="select" required defaultValue="">
              <option value="" disabled>
                — Chọn danh mục —
              </option>
              {categories.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </Field>
        )}
        <div className="row" style={{ flexWrap: "wrap" }}>
          <span className="muted">
            Bắt buộc có <code>manifest.csv</code>: chọn cùng các file, hoặc để chung thư mục với các file rồi nén thành
            ZIP. Cách điền xem trong file mẫu.
          </span>
          {/* v0.15: hướng dẫn chi tiết nằm trong HUONG-DAN.txt của file mẫu, không hiện dài trên trang */}
          <a className="btn btn-sm" href="/api/imports/template.zip" download>
            <Download size={14} aria-hidden /> Tải file mẫu (manifest.csv + hướng dẫn)
          </a>
        </div>
        {/* P2-03: lô scan chữ viết tay -> OCR trên hàng đợi ocr_hw (cùng ô với trang tải lên) */}
        <SlotList items={uploadFields} props={{}} />
        <div>
          <button className="btn btn-primary" type="submit" disabled={start.isPending}>
            {start.isPending ? "Đang tải lên..." : "Bắt đầu nhập"}
          </button>
        </div>
      </form>
      {history.length > 0 && (
        <div className="card" style={{ marginTop: 16 }}>
          <h3>Lô gần đây (trên trình duyệt này)</h3>
          <ul>
            {history.map((id) => (
              <li key={id}>
                <Link to={`/imports/${id}`}>{id}</Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

const DONE = new Set(["completed", "failed"]);
const PENDING_POLL_MS = 10_000; // chờ OCR + tự phân loại (D-10) sau khi lô đã nhập xong
const SOURCE: Record<string, [string, "ok" | "warn" | "info" | "neutral"]> = {
  user: ["Người dùng chọn", "neutral"],
  auto: ["Tự động", "info"],
  pending: ["Chờ phân loại", "warn"],
};
const FILE_STATUS: Record<string, [string, "ok" | "danger" | "info"]> = {
  imported: ["Đã nhập", "ok"],
  importing: ["Đã nhập", "ok"],
  error: ["Lỗi", "danger"],
};

export function ImportReportPage() {
  const { jobId = "" } = useParams();
  const report = useQuery({
    queryKey: ["import", jobId],
    queryFn: () => api<ImportReport>(`/api/imports/${jobId}`),
    refetchInterval: (q) => {
      const data = q.state.data;
      if (!data || !DONE.has(data.status)) return POLL_MS;
      return data.files.some((f) => f.category_source === "pending") ? PENDING_POLL_MS : false;
    },
  });
  if (report.isPending) return <Loading />;
  if (isNoAccess(report.error)) return <NoAccessPage />;
  if (report.error || !report.data) return <ErrorBox error={report.error} />;
  const r = report.data;
  return (
    <div className="stack">
      <PageHeader
        icon={ClipboardList}
        title="Báo cáo nhập hàng loạt"
        subtitle={`Bắt đầu ${formatDateTime(r.queued_at)}${r.finished_at ? ` · xong ${formatDateTime(r.finished_at)}` : ""}`}
        actions={
          <Link className="btn" to="/imports">
            Nhập lô khác
          </Link>
        }
      />
      <div className="card stack">
        <div className="row">
          <JobBadge status={r.status} />
          <span>
            {r.imported}/{r.total} file đã nhập · {r.errors} lỗi
          </span>
          {r.error_code && <Badge tone="danger">{r.error_code}</Badge>}
        </div>
        {!DONE.has(r.status) && <ProgressBar value={r.progress} />}
      </div>
      <table className="table">
        <thead>
          <tr>
            <th>File</th>
            <th>Kết quả</th>
            <th>Danh mục</th>
            <th>Chi tiết</th>
          </tr>
        </thead>
        <tbody>
          {r.files.map((f) => {
            const [label, tone] = FILE_STATUS[f.status ?? ""] ?? [f.status ?? "—", "info"];
            return (
              <tr key={f.name}>
                <td>{f.name}</td>
                <td>
                  <Badge tone={tone}>{label}</Badge>
                </td>
                <td>
                  {f.category_source ? (
                    <span className="row" style={{ gap: 6 }}>
                      {f.category_name}
                      <Badge tone={SOURCE[f.category_source]?.[1] ?? "neutral"}>
                        {SOURCE[f.category_source]?.[0] ?? f.category_source}
                      </Badge>
                    </span>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {f.document_id ? (
                    <span>
                      <Link to={`/documents/${f.document_id}`}>Mở tài liệu</Link>
                      {f.attachments ? <span className="muted"> · {f.attachments} tài liệu đi kèm</span> : null}
                      {f.duplicates?.length ? (
                        <span className="stack" style={{ gap: 2, marginTop: 4 }}>
                          <Badge tone="warn">Có thể trùng</Badge>
                          {f.duplicates.map((d) => (
                            <span key={d.id} className="muted">
                              {d.matches.includes("file") ? "Trùng file với " : "Trùng tiêu đề với "}
                              <Link to={`/documents/${d.id}`}>
                                <DocTitle title={d.title} />
                              </Link>
                            </span>
                          ))}
                        </span>
                      ) : null}
                    </span>
                  ) : (
                    <span>
                      {f.message} {f.code && <code>({f.code})</code>}
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
