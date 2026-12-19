import { FileQuestion } from "lucide-react";
import { Link } from "react-router";

/** v0.23: trang chung cho đường dẫn sai, tính năng chưa bật, trang/tài liệu không có quyền xem. Cùng một thông báo
 *  cho "không tồn tại" và "không có quyền" để không lộ tài liệu nào có thật. Máy chủ vẫn là nơi kiểm quyền. */
export function NoAccessPage() {
  return (
    <div
      className="card"
      role="alert"
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 4,
        padding: "48px 24px",
        textAlign: "center",
        color: "var(--c-muted)",
      }}
    >
      <FileQuestion size={40} aria-hidden />
      <h2 style={{ margin: "8px 0 0", color: "var(--c-text)" }}>Trang không có hoặc không có quyền truy cập</h2>
      <p style={{ margin: "0 0 12px" }}>
        Đường dẫn có thể đã sai, tài liệu đã bị xóa, hoặc tài khoản của bạn không được phép xem nội dung này.
      </p>
      <Link to="/" className="btn btn-primary">
        Về trang chủ
      </Link>
    </div>
  );
}
