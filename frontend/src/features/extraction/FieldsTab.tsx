import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { useJob } from "@/features/jobs";
import { api } from "@/shared/api/client";
import type { Field as FieldT, Fields } from "@/shared/api/types";
import { isoToDmy } from "@/shared/components/DateInput";
import { Badge, ErrorBox, JobBadge, Loading } from "@/shared/components/ui";
import type { DocumentSlotProps } from "@/shared/types/feature";

/** BUG-36: trường ngày lưu yyyy-mm-dd, hiển thị và nhập theo dd/mm/yyyy (máy chủ kiểm tra ngày có thật). */
const DATE_FIELDS = new Set(["ngay_ban_hanh"]);

function FieldRow({ docId, field, canEdit }: { docId: string; field: FieldT; canEdit: boolean }) {
  const client = useQueryClient();
  const isDate = DATE_FIELDS.has(field.field_name);
  const shown = (v: string | null | undefined) => (isDate && v ? isoToDmy(v) || v : (v ?? ""));
  const [value, setValue] = useState(shown(field.field_value));
  const save = useMutation({
    mutationFn: (verified: boolean) =>
      api<FieldT>(`/api/documents/${docId}/fields/${field.field_name}`, {
        method: "PUT",
        json: { field_value: value.trim() || null, is_verified: verified },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["fields", docId] }),
  });
  const changed = value !== shown(field.field_value);
  // v0.23: xác nhận trường trống / khác kết quả trích xuất tự động phải bấm "Vẫn xác nhận"
  const [warning, setWarning] = useState<string | null>(null);
  const auto = !!field.extracted_method && field.extracted_method !== "manual" && !!field.field_value;
  const confirm = () => {
    if (!value.trim()) setWarning("Trường đang để trống. Bạn vẫn muốn xác nhận trường trống?");
    else if (changed && auto)
      setWarning(`Giá trị xác nhận khác với kết quả trích xuất tự động: "${shown(field.field_value)}".`);
    else save.mutate(true);
  };
  return (
    <tr>
      <td>
        <strong>{field.label}</strong>
      </td>
      <td>
        {canEdit ? (
          <input
            className="input"
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              setWarning(null);
            }}
            aria-label={field.label}
            placeholder={isDate ? "dd/mm/yyyy" : undefined}
          />
        ) : (
          shown(field.field_value) || <span className="muted">—</span>
        )}
        <ErrorBox error={save.error} />
        {warning && (
          <div role="alert" className="stack" style={{ gap: 6, marginTop: 6, color: "var(--c-warn)" }}>
            <span>{warning}</span>
            <div className="row">
              <button
                className="btn btn-sm btn-primary"
                onClick={() => save.mutate(true, { onSuccess: () => setWarning(null) })}
                disabled={save.isPending}
              >
                Vẫn xác nhận
              </button>
              <button className="btn btn-sm" onClick={() => setWarning(null)} disabled={save.isPending}>
                Hủy
              </button>
            </div>
          </div>
        )}
      </td>
      <td>
        {field.is_verified ? <Badge tone="ok">Đã xác nhận</Badge> : <Badge tone="warn">Chưa xác nhận</Badge>}
        <div className="muted" title={field.extracted_method ?? undefined}>
          {field.extracted_method === "manual" ? "nhập tay" : field.extracted_method ? "tự động" : ""}
        </div>
      </td>
      <td>
        {canEdit && (
          <div className="row">
            <button className="btn btn-sm btn-primary" onClick={confirm} disabled={save.isPending || !!warning}>
              {changed ? "Lưu & xác nhận" : "Xác nhận"}
            </button>
            {field.is_verified && !changed && (
              <button className="btn btn-sm" onClick={() => save.mutate(false)} disabled={save.isPending}>
                Bỏ xác nhận
              </button>
            )}
          </div>
        )}
      </td>
    </tr>
  );
}

/** P2-04 (UC-21): trường chưa xác nhận hiển thị rõ; sửa/xác nhận có audit; chạy lại -> job EXTRACT. */
export function FieldsTab({ document }: DocumentSlotProps) {
  const client = useQueryClient();
  const fields = useQuery({
    queryKey: ["fields", document.id],
    queryFn: () => api<Fields>(`/api/documents/${document.id}/fields`),
  });
  const [jobId, setJobId] = useState<string | null>(null);
  useJob(jobId, () => client.invalidateQueries({ queryKey: ["fields", document.id] }));
  const extract = useMutation({
    mutationFn: () => api<{ job_id: string }>(`/api/documents/${document.id}/fields/extract`, { method: "POST" }),
    onSuccess: (r) => setJobId(r.job_id),
  });

  if (fields.isPending) return <Loading />;
  if (fields.error || !fields.data) return <ErrorBox error={fields.error} />;
  return (
    <div className="stack">
      <div className="row">
        <span className="muted">Trích xuất tự động:</span>
        <JobBadge status={fields.data.job_status} />
        {document.can_edit && (
          <button className="btn btn-sm" onClick={() => extract.mutate()} disabled={extract.isPending}>
            Trích xuất lại
          </button>
        )}
      </div>
      <ErrorBox error={extract.error} />
      <table className="table">
        <thead>
          <tr>
            <th>Trường</th>
            <th>Giá trị</th>
            <th>Trạng thái</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {fields.data.items.map((f) => (
            <FieldRow
              key={`${f.field_name}-${f.field_value}-${f.is_verified}`}
              docId={document.id}
              field={f}
              canEdit={document.can_edit}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}
