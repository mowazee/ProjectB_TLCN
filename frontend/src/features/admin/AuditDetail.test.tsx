import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AuditDetail } from "./AuditDetail";

describe("BUG-62: chi tiết nhật ký dạng bảng Trước / Sau", () => {
  it("hiện tên trường, giá trị tiếng Việt và đánh dấu trường đổi", () => {
    render(
      <AuditDetail
        before={{ title: "TEST_cu", lifecycle_status: "active", has_physical_copy: false }}
        after={{ title: "TEST_moi", lifecycle_status: "active", has_physical_copy: true }}
      />,
    );
    const table = screen.getByRole("table", { name: "Chi tiết thay đổi" });
    const title = within(table).getByText("Tiêu đề").closest("tr")!;
    expect(title).toHaveTextContent("TEST_cu");
    expect(title).toHaveTextContent("TEST_moi");
    expect(within(table).getAllByText("Đang dùng")).toHaveLength(2);
    expect(within(table).getByText("Có bản cứng").closest("tr")).toHaveTextContent("KhôngCó");
    expect(screen.queryByText(/lifecycle_status/)).toBeNull();
  });

  it("không có dữ liệu chi tiết", () => {
    render(<AuditDetail before={null} after={null} />);
    expect(screen.getByText("Bản ghi này không có dữ liệu chi tiết.")).toBeInTheDocument();
  });
});
