import { useMutation } from "@tanstack/react-query";
import { History } from "lucide-react";
import { useState, type FormEvent } from "react";

import { api } from "@/shared/api/client";
import { ErrorBox, Field, Modal, fieldErrors } from "@/shared/components/ui";

/** v0.20: Admin xóa nhật ký thao tác thùng rác (khác "Giữ tài liệu trong thùng rác": cấu hình đó xóa TÀI LIỆU). */
export function TrashLogsCard() {
  const [days, setDays] = useState("0");
  const [confirming, setConfirming] = useState(false);
  const [password, setPassword] = useState("");
  const clear = useMutation({
    mutationFn: () =>
      api<{ deleted: number }>("/api/audit/trash-logs/clear", {
        method: "POST",
        json: { older_than_days: Number(days), current_password: password },
      }),
    onSuccess: () => {
      setConfirming(false);
      setPassword("");
    },
  });
  const wrongPassword = fieldErrors(clear.error).current_password;
  const n = Number(days);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    clear.reset();
    setConfirming(true);
  };
  const confirmed = (e: FormEvent) => {
    e.preventDefault();
    clear.mutate();
  };

  return (
    <>
      <form className="card stack" style={{ maxWidth: 640 }} onSubmit={submit} aria-label="Nhật ký thùng rác">
        <div>
          <h2 style={{ margin: "0 0 6px", display: "flex", alignItems: "center", gap: 8 }}>
            <History size={20} aria-hidden /> Nhật ký thao tác thùng rác
          </h2>
          <p className="muted" style={{ margin: 0 }}>
            Xóa các dòng nhật ký về chuyển tài liệu vào thùng rác, khôi phục, xóa vĩnh viễn và dọn thùng rác. Không ảnh
            hưởng tài liệu và số liệu thống kê; hệ thống luôn giữ lại một dòng ghi ai đã xóa nhật ký, lúc nào.
          </p>
        </div>
        <Field
          label="Chỉ xóa nhật ký cũ hơn (ngày)"
          htmlFor="trash-log-days"
          hint="0 = xóa toàn bộ nhật ký thao tác thùng rác"
        >
          <input
            id="trash-log-days"
            className="input"
            type="number"
            min={0}
            max={3650}
            required
            value={days}
            onChange={(e) => setDays(e.target.value)}
          />
        </Field>
        <div className="row">
          <button className="btn btn-danger" type="submit" disabled={clear.isPending}>
            Xóa nhật ký thùng rác
          </button>
          {clear.isSuccess && (
            <span className="muted" role="status">
              Đã xóa {clear.data.deleted} dòng nhật ký.
            </span>
          )}
        </div>
      </form>
      {confirming && (
        <Modal
          title="Xác nhận xóa nhật ký"
          onClose={() => {
            setConfirming(false);
            setPassword("");
          }}
          closeLabel="Hủy"
          actions={
            <button className="btn btn-danger" type="submit" form="confirm-trash-logs" disabled={clear.isPending}>
              {clear.isPending ? "Đang xóa..." : "Xác nhận xóa"}
            </button>
          }
        >
          <form id="confirm-trash-logs" className="stack" onSubmit={confirmed}>
            <p style={{ margin: 0 }}>
              {n > 0
                ? `Xóa nhật ký thao tác thùng rác cũ hơn ${n} ngày. Không hoàn tác được.`
                : "Xóa TOÀN BỘ nhật ký thao tác thùng rác. Không hoàn tác được."}{" "}
              Nhập mật khẩu tài khoản của bạn để xác nhận.
            </p>
            <ErrorBox error={clear.error && !wrongPassword ? clear.error : null} />
            <Field label="Mật khẩu của bạn" htmlFor="trash-log-password" error={wrongPassword && "Mật khẩu không đúng"}>
              <input
                id="trash-log-password"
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
