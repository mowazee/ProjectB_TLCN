import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { DateInput, dmyToIso, isoToDmy, maskDmy } from "./DateInput";

describe("chuyển đổi dd/mm/yyyy (v0.24)", () => {
  it("iso <-> dd/mm/yyyy, chỉ nhận ngày có thật", () => {
    expect(isoToDmy("2026-12-20")).toBe("20/12/2026");
    expect(isoToDmy("")).toBe("");
    expect(dmyToIso("20/12/2026")).toBe("2026-12-20");
    expect(dmyToIso("31/02/2026")).toBeNull();
    expect(dmyToIso("12/2026")).toBeNull();
  });

  it("tự chèn dấu / khi gõ, bỏ ký tự không phải số", () => {
    expect(maskDmy("2")).toBe("2");
    expect(maskDmy("2012")).toBe("20/12");
    expect(maskDmy("20122026999")).toBe("20/12/2026");
    expect(maskDmy("20/1a2")).toBe("20/12");
  });
});

function Harness({ onChange }: { onChange: (v: string) => void }) {
  const [value, setValue] = useState("2026-01-05");
  return (
    <DateInput
      aria-label="Từ ngày"
      value={value}
      onChange={(v) => {
        setValue(v);
        onChange(v);
      }}
    />
  );
}

describe("DateInput", () => {
  it("hiển thị dd/mm/yyyy; gõ đủ ngày hợp lệ thì báo yyyy-mm-dd; gõ dở rời ô thì trả lại", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    const input = screen.getByLabelText("Từ ngày");
    expect(input).toHaveValue("05/01/2026");
    expect(input).toHaveAttribute("placeholder", "dd/mm/yyyy");

    await user.clear(input);
    expect(onChange).toHaveBeenLastCalledWith("");
    await user.type(input, "20122026");
    expect(input).toHaveValue("20/12/2026");
    expect(onChange).toHaveBeenLastCalledWith("2026-12-20");

    await user.clear(input);
    await user.type(input, "3102");
    await user.tab();
    expect(input).toHaveValue(""); // giá trị đang dùng là "" (vừa xóa)
    expect(screen.getByRole("button", { name: "Chọn từ ngày trên lịch" })).toBeInTheDocument();
  });
});
