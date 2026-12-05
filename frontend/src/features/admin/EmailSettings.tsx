import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mail, Send } from "lucide-react";
import { useState, type FormEvent } from "react";

import { api } from "@/shared/api/client";
import type { EmailSettings } from "@/shared/api/types";
import { Badge, ErrorBox, Field, Loading, Modal, fieldErrors } from "@/shared/components/ui";

const KEY = ["admin-settings-email"];
const URL = "/api/admin/settings/email";

type Security = EmailSettings["security"];
interface FormState {
  host: string;
  port: string;
  security: Security;
  username: string;
  password: string;
  from_addr: string;
}

const SOURCE: Record<EmailSettings["source"], { tone: "ok" | "info" | "warn"; label: string }> = {
  database: { tone: "ok", label: "Đang dùng cấu hình lưu trên giao diện" },
  env: { tone: "info", label: "Đang dùng cấu hình mặc định của server (.env)" },
  none: { tone: "warn", label: "Chưa cấu hình – chia sẻ ra ngoài và quên mật khẩu đang tắt" },
};

const PORT_OF: Record<Security, string> = { starttls: "587", ssl: "465", none: "25" };

/** v0.17: Admin đổi cấu hình SMTP (chia sẻ ra ngoài, quên mật khẩu, nhắc hiệu lực) mà không cần sửa .env. */
export function EmailSettingsCard() {
  const client = useQueryClient();
  const current = useQuery({ queryKey: KEY, queryFn: () => api<EmailSettings>(URL) });
  const [form, setForm] = useState<FormState | null>(null);
  const [confirm, setConfirm] = useState<"save" | "reset" | null>(null);
  const [password, setPassword] = useState("");

  const done = (data: EmailSettings) => {
    client.setQueryData(KEY, data);
    setConfirm(null);
    setPassword("");
    setForm(null);
  };
  const save = useMutation({
    mutationFn: (body: FormState & { current_password: string }) =>
      api<EmailSettings>(URL, { method: "PUT", json: { ...body, port: Number(body.port) } }),
    onSuccess: done,
  });
  const reset = useMutation({
    mutationFn: (current_password: string) =>
      api<EmailSettings>(`${URL}/reset`, { method: "POST", json: { current_password } }),
    onSuccess: done,
  });
  const test = useMutation({ mutationFn: () => api<{ sent_to: string }>(`${URL}/test`, { method: "POST" }) });

  if (current.isPending) return <Loading />;
  if (current.error || !current.data) return <ErrorBox error={current.error} />;
  const d = current.data;
  const values: FormState = form ?? {
    host: d.host,
    port: String(d.port),
    security: d.security,
    username: d.username,
    password: "",
    from_addr: d.from_addr,
  };
  const set = (patch: Partial<FormState>) => setForm({ ...values, ...patch });
  const errors = fieldErrors(save.error);
  const pending = save.isPending || reset.isPending;
  const disabled = !d.editable;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setConfirm("save");
  };
  const confirmed = (e: FormEvent) => {
    e.preventDefault();
    if (confirm === "save") save.mutate({ ...values, current_password: password });
    else reset.mutate(password);
  };
  const confirmError = confirm === "save" ? save.error : reset.error;
  const wrongPassword = fieldErrors(confirmError).current_password;

  return (
    <>
      <form className="card stack" style={{ maxWidth: 640 }} onSubmit={submit} aria-label="Cấu hình email">
        <div>
          <h2 style={{ margin: "0 0 6px", display: "flex", alignItems: "center", gap: 8 }}>
            <Mail size={20} aria-hidden /> Cấu hình email (SMTP)
          </h2>
          <p className="muted" style={{ margin: "0 0 8px" }}>
            Dùng cho chia sẻ tài liệu ra ngoài, quên mật khẩu và nhắc hiệu lực tài liệu. Lưu hoặc đổi cấu hình phải nhập
            lại mật khẩu của bạn; các Quản trị viên nhận thư báo mỗi khi cấu hình thay đổi.
          </p>
          <Badge tone={SOURCE[d.source].tone}>{SOURCE[d.source].label}</Badge>
        </div>
        {disabled && (
          <p className="muted" role="note">
            Server chưa đặt khóa mã hóa <code>SETTINGS_SECRET_KEY</code> nên chưa đổi được cấu hình trên giao diện (cấu
            hình hiện tại lấy từ file .env của server).
          </p>
        )}
        {!confirm && <ErrorBox error={save.error && !wrongPassword ? save.error : null} />}

        <div className="row" style={{ alignItems: "flex-start" }}>
          <div style={{ flex: 3, minWidth: 220 }}>
            <Field label="Máy chủ SMTP" htmlFor="smtp-host" hint="Gmail: smtp.gmail.com" error={errors.host}>
              <input
                id="smtp-host"
                className="input"
                required
                disabled={disabled}
                value={values.host}
                onChange={(e) => set({ host: e.target.value })}
              />
            </Field>
          </div>
          <div style={{ flex: 1, minWidth: 100 }}>
            <Field label="Cổng" htmlFor="smtp-port" error={errors.port}>
              <input
                id="smtp-port"
                className="input"
                type="number"
                required
                disabled={disabled}
                value={values.port}
                onChange={(e) => set({ port: e.target.value })}
              />
            </Field>
          </div>
        </div>
        <Field label="Bảo mật kết nối" htmlFor="smtp-security" error={errors.security}>
          <select
            id="smtp-security"
            className="input"
            disabled={disabled}
            value={values.security}
            onChange={(e) => {
              const security = e.target.value as Security;
              set({ security, port: PORT_OF[security] });
            }}
          >
            <option value="starttls">STARTTLS (cổng 587 – khuyên dùng)</option>
            <option value="ssl">SSL/TLS (cổng 465)</option>
            <option value="none">Không mã hóa (chỉ dùng thử nghiệm)</option>
          </select>
        </Field>
        <Field label="Tài khoản" htmlFor="smtp-user" hint="Thường là địa chỉ email" error={errors.username}>
          <input
            id="smtp-user"
            className="input"
            autoComplete="off"
            disabled={disabled}
            value={values.username}
            onChange={(e) => set({ username: e.target.value })}
          />
        </Field>
        <Field
          label="Mật khẩu SMTP"
          htmlFor="smtp-password"
          hint={
            d.password_set
              ? "Đã có mật khẩu – để trống nếu giữ nguyên. Gmail: dùng App password 16 ký tự."
              : "Gmail: dùng App password 16 ký tự (không phải mật khẩu đăng nhập Gmail)."
          }
          error={errors.password}
        >
          <input
            id="smtp-password"
            className="input"
            type="password"
            autoComplete="new-password"
            placeholder={d.password_set ? "••••••••" : ""}
            disabled={disabled}
            value={values.password}
            onChange={(e) => set({ password: e.target.value })}
          />
        </Field>
        <Field
          label="Email gửi đi"
          htmlFor="smtp-from"
          hint="Để trống thì dùng Tài khoản làm địa chỉ gửi"
          error={errors.from_addr}
        >
          <input
            id="smtp-from"
            className="input"
            type="email"
            disabled={disabled}
            value={values.from_addr}
            onChange={(e) => set({ from_addr: e.target.value })}
          />
        </Field>

        <div className="row" style={{ flexWrap: "wrap" }}>
          <button className="btn btn-primary" type="submit" disabled={disabled || pending || form === null}>
            Lưu cấu hình email
          </button>
          <button
            className="btn"
            type="button"
            onClick={() => test.mutate()}
            disabled={test.isPending || d.source === "none" || form !== null}
            title={form !== null ? "Lưu cấu hình trước khi gửi thử" : undefined}
          >
            <Send size={16} aria-hidden /> {test.isPending ? "Đang gửi..." : "Gửi email thử"}
          </button>
          {d.source === "database" && (
            <button className="btn" type="button" onClick={() => setConfirm("reset")} disabled={pending}>
              Dùng cấu hình mặc định (.env)
            </button>
          )}
        </div>
        {test.isSuccess && (
          <p className="muted" role="status">
            Đã gửi thư thử tới {test.data.sent_to}. Kiểm tra hộp thư (cả mục thư rác).
          </p>
        )}
        <ErrorBox error={test.error} />
        {save.isSuccess && form === null && <span className="muted">Đã lưu cấu hình email.</span>}
      </form>

      {confirm && (
        <Modal
          title="Xác nhận mật khẩu"
          onClose={() => {
            setConfirm(null);
            setPassword("");
          }}
          closeLabel="Hủy"
          actions={
            <button className="btn btn-primary" type="submit" form="confirm-email-settings" disabled={pending}>
              {pending ? "Đang lưu..." : "Xác nhận"}
            </button>
          }
        >
          <form id="confirm-email-settings" className="stack" onSubmit={confirmed}>
            <p style={{ margin: 0 }}>
              {confirm === "save"
                ? "Nhập mật khẩu tài khoản của bạn để lưu cấu hình email."
                : "Nhập mật khẩu tài khoản của bạn để xóa cấu hình trên giao diện và dùng lại cấu hình mặc định của server."}
            </p>
            <ErrorBox error={confirmError && !wrongPassword ? confirmError : null} />
            <Field label="Mật khẩu của bạn" htmlFor="confirm-password" error={wrongPassword && "Mật khẩu không đúng"}>
              <input
                id="confirm-password"
                className="input"
                type="password"
                autoComplete="current-password"
                required
                autoFocus
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </Field>
          </form>
        </Modal>
      )}
    </>
  );
}
