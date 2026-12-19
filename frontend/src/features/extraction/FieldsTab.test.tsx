import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { DocumentOut } from "@/shared/api/types";
import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { FieldsTab } from "./FieldsTab";

const field = (over: Record<string, unknown>) => ({
  field_name: "so_hieu",
  label: "Số hiệu",
  field_value: "12/QĐ",
  extracted_method: "regex",
  is_verified: false,
  ...over,
});

function render(f: object) {
  const calls = mockFetch({
    "GET /api/auth/me": { body: SESSION },
    "GET /api/documents/d1/fields": { body: { items: [f], job_id: null, job_status: "completed" } },
    "PUT /api/documents/d1/fields/so_hieu": { body: f },
  });
  renderWithProviders(<FieldsTab document={{ id: "d1", can_edit: true } as DocumentOut} />);
  return calls;
}

const puts = (calls: ReturnType<typeof mockFetch>) => calls.filter((c) => c.method === "PUT");

describe("Xác nhận trường trích xuất (v0.23)", () => {
  it("giá trị khác kết quả tự động: cảnh báo kèm giá trị gốc, Vẫn xác nhận mới lưu", async () => {
    const user = userEvent.setup();
    const calls = render(field({}));
    const input = await screen.findByLabelText("Số hiệu");
    await user.clear(input);
    await user.type(input, "13/QĐ");
    await user.click(screen.getByRole("button", { name: "Lưu & xác nhận" }));
    expect(screen.getByRole("alert")).toHaveTextContent('khác với kết quả trích xuất tự động: "12/QĐ"');
    expect(puts(calls)).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Vẫn xác nhận" }));
    expect(puts(calls)[0].body).toEqual({ field_value: "13/QĐ", is_verified: true });
  });

  it("trường trống: cảnh báo; Hủy thì không lưu", async () => {
    const user = userEvent.setup();
    const calls = render(field({}));
    await user.clear(await screen.findByLabelText("Số hiệu"));
    await user.click(screen.getByRole("button", { name: "Lưu & xác nhận" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Trường đang để trống");
    await user.click(screen.getByRole("button", { name: "Hủy" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(puts(calls)).toHaveLength(0);
  });

  it("giữ nguyên giá trị tự động: xác nhận ngay, không cảnh báo", async () => {
    const user = userEvent.setup();
    const calls = render(field({}));
    await user.click(await screen.findByRole("button", { name: "Xác nhận" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(puts(calls)[0].body).toEqual({ field_value: "12/QĐ", is_verified: true });
  });
});
