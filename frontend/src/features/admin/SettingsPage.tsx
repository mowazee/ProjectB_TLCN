import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Settings } from "lucide-react";
import { useState, type FormEvent } from "react";

import { api } from "@/shared/api/client";
import type { SystemSettings } from "@/shared/api/types";
import { ErrorBox, Field, Loading, PageHeader } from "@/shared/components/ui";

import { EmailSettingsCard } from "./EmailSettings";

/** FR-14 (SDD v0.13): Admin cấu hình thời gian lưu thùng rác và audit log (audit tối thiểu 180 ngày); v0.17: email. */
export function SettingsPage() {
  const client = useQueryClient();
  const current = useQuery({ queryKey: ["admin-settings"], queryFn: () => api<SystemSettings>("/api/admin/settings") });
  const save = useMutation({
    mutationFn: (data: SystemSettings) => api<SystemSettings>("/api/admin/settings", { method: "PUT", json: data }),
    onSuccess: (data) => client.setQueryData(["admin-settings"], data),
  });
  const [form, setForm] = useState<{
    trash: string;
    trashLog: string;
    audit: string;
    jobs: string;
    notices: string;
  } | null>(null);

  if (current.isPending) return <Loading />;
  const values = form ?? {
    trash: String(current.data?.trash_retention_days ?? ""),
    trashLog: String(current.data?.trash_log_retention_days ?? ""),
    audit: String(current.data?.audit_retention_days ?? ""),
    jobs: String(current.data?.job_retention_days ?? ""),
    notices: String(current.data?.notification_retention_days ?? ""),
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate(
      {
        trash_retention_days: Number(values.trash),
        trash_log_retention_days: Number(values.trashLog),
        audit_retention_days: Number(values.audit),
        job_retention_days: Number(values.jobs),
        notification_retention_days: Number(values.notices),
      },
      { onSuccess: () => setForm(null) },
    );
  };

  return (
    <div>
      <PageHeader
        icon={Settings}
        title="Cấu hình hệ thống"
        subtitle="Thời gian lưu trữ dữ liệu (áp dụng từ lượt dọn kế tiếp) và cấu hình gửi email."
      />
      <ErrorBox error={current.error} />
      <form className="card stack" style={{ maxWidth: 520 }} onSubmit={submit}>
        <ErrorBox error={save.error} />
        <Field
          label="Giữ tài liệu trong thùng rác (ngày)"
          htmlFor="trash"
          hint="1–365 ngày. Quá hạn, hệ thống xóa cứng tài liệu và không khôi phục được."
        >
          <input
            id="trash"
            className="input"
            type="number"
            min={1}
            max={365}
            required
            value={values.trash}
            onChange={(e) => setForm({ ...values, trash: e.target.value })}
          />
        </Field>
        <Field
          label="Lưu nhật ký tài liệu đã xóa vĩnh viễn (ngày)"
          htmlFor="trash-log"
          hint="1–3650 ngày. Dòng nhật ký trong Thùng rác của tài liệu đã quá hạn khôi phục hoặc đã bị Xóa ngay; quá số ngày này hệ thống tự xóa dòng nhật ký."
        >
          <input
            id="trash-log"
            className="input"
            type="number"
            min={1}
            max={3650}
            required
            value={values.trashLog}
            onChange={(e) => setForm({ ...values, trashLog: e.target.value })}
          />
        </Field>
        <Field
          label="Lưu audit log (ngày)"
          htmlFor="audit"
          hint="Tối thiểu 180, tối đa 3650 ngày. Chỉ xóa log vận hành (đăng nhập, quản trị, lượt xem/tải); lịch sử thay đổi của tài liệu được lưu vĩnh viễn. Số liệu thống kê không bị mất."
        >
          <input
            id="audit"
            className="input"
            type="number"
            min={180}
            max={3650}
            required
            value={values.audit}
            onChange={(e) => setForm({ ...values, audit: e.target.value })}
          />
        </Field>
        <Field
          label="Lưu hàng đợi xử lý (ngày)"
          htmlFor="jobs"
          hint="7–365 ngày. Xóa các lượt xử lý đã kết thúc cũ hơn số ngày này; luôn giữ lượt mới nhất của mỗi tài liệu (trạng thái OCR không mất). Số liệu Tổng quan và Thống kê không bị ảnh hưởng."
        >
          <input
            id="jobs"
            className="input"
            type="number"
            min={7}
            max={365}
            required
            value={values.jobs}
            onChange={(e) => setForm({ ...values, jobs: e.target.value })}
          />
        </Field>
        <Field
          label="Lưu thông báo đã đọc (ngày)"
          htmlFor="notices"
          hint="7–365 ngày, mặc định 90. Thông báo đã đọc tạo cách đây quá số ngày này được hệ thống tự xóa; thông báo chưa đọc được giữ đến khi người nhận đọc."
        >
          <input
            id="notices"
            className="input"
            type="number"
            min={7}
            max={365}
            required
            value={values.notices}
            onChange={(e) => setForm({ ...values, notices: e.target.value })}
          />
        </Field>
        <div className="row">
          <button className="btn btn-primary" type="submit" disabled={save.isPending || form === null}>
            Lưu cấu hình
          </button>
          {save.isSuccess && form === null && <span className="muted">Đã lưu.</span>}
        </div>
      </form>
      <div style={{ marginTop: 20 }}>
        <EmailSettingsCard />
      </div>
    </div>
  );
}
