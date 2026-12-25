import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Modal } from "./ui";

function setup() {
  const onClose = vi.fn();
  render(
    <Modal title="Tạo phòng ban" onClose={onClose}>
      <label>
        Tên
        <input />
      </label>
      <input role="combobox" aria-label="Tìm người" />
    </Modal>,
  );
  const backdrop = screen.getByRole("dialog").parentElement!;
  return { onClose, backdrop, user: userEvent.setup() };
}

describe("BUG-53: bấm ra ngoài hộp thoại khi đã nhập dữ liệu", () => {
  it("chưa nhập gì: bấm ra ngoài đóng ngay", () => {
    const { onClose, backdrop } = setup();
    fireEvent.mouseDown(backdrop);
    expect(onClose).toHaveBeenCalled();
  });

  it("đã nhập: hỏi lại; Tiếp tục nhập giữ hộp thoại, Bỏ và đóng mới đóng", async () => {
    const { onClose, backdrop, user } = setup();
    await user.type(screen.getByLabelText("Tên"), "TEST du lieu nhap do");
    fireEvent.mouseDown(backdrop);
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Bỏ dữ liệu đang nhập");
    await user.click(screen.getByRole("button", { name: "Tiếp tục nhập" }));
    expect(screen.getByLabelText("Tên")).toHaveValue("TEST du lieu nhap do");
    await user.keyboard("{Escape}");
    await user.click(screen.getByRole("button", { name: "Bỏ và đóng" }));
    expect(onClose).toHaveBeenCalled();
  });

  it("ô tìm kiếm không tính là dữ liệu đang nhập", async () => {
    const { onClose, backdrop, user } = setup();
    await user.type(screen.getByLabelText("Tìm người"), "ke");
    fireEvent.mouseDown(backdrop);
    expect(onClose).toHaveBeenCalled();
  });
});
