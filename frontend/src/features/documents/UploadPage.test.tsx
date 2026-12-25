import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { mockFetch, renderWithProviders, SESSION } from "@/test/utils";

import { UploadPage } from "./UploadPage";

const CATEGORIES = [
  { id: 1, name: "Hợp đồng", code: "HOP-DONG", is_active: true, is_system: false },
  { id: 9, name: "Chưa phân loại", code: "CHUA-PHAN-LOAI", is_active: true, is_system: true },
];

const DUP = {
  id: "old-1",
  title: "a",
  approval_status: "draft",
  created_at: "2026-12-01T03:00:00Z",
  matches: ["file", "title"],
};

function render(features: string[], duplicates: unknown[] = []) {
  const calls = mockFetch({
    "GET /api/auth/me": { body: { ...SESSION, features } },
    "GET /api/categories": { body: CATEGORIES },
    "POST /api/documents/duplicates": { body: duplicates }, // v0.23: kiểm tra trùng trước khi tải lên
    "POST /api/documents": { status: 201, body: { document_id: "d1", job_id: "j1" } },
    "GET /api/jobs/j1": { body: { id: "j1", status: "queued", progress: 0 } },
  });
  renderWithProviders(<UploadPage />, { route: "/documents/upload" });
  return calls;
}

const sent = (calls: ReturnType<typeof mockFetch>) => {
  const call = calls.find((c) => c.method === "POST" && c.url === "/api/documents");
  return call?.body as FormData;
};

// jsdom không coi file do user.upload gán là đã chọn khi kiểm tra required: gửi form trực tiếp
const submit = () =>
  fireEvent.submit(screen.getByRole("button", { name: /Tải lên/ }).closest("form") as HTMLFormElement);

async function pickFile(user: ReturnType<typeof userEvent.setup>) {
  await user.upload(screen.getByLabelText("File"), new File(["%PDF-1.4"], "a.pdf", { type: "application/pdf" }));
}

describe("UploadPage - cách chọn danh mục (D-10)", () => {
  it("mặc định Danh mục gợi ý: không hiện ô chọn, gửi category_mode=auto", async () => {
    const user = userEvent.setup();
    const calls = render(["classification"]);
    const auto = await screen.findByRole("radio", { name: /Danh mục gợi ý/ });
    expect(auto).toHaveAttribute("aria-checked", "true");
    expect(screen.queryByLabelText("Chọn danh mục")).not.toBeInTheDocument();

    await pickFile(user);
    submit();
    expect(await screen.findByText(/Danh mục sẽ được tự chọn sau khi OCR xong/)).toBeInTheDocument();
    const form = sent(calls);
    expect(form.get("category_mode")).toBe("auto");
    expect(form.get("category_id")).toBeNull();
  });

  it("Tôi chọn danh mục: hiện ô chọn, không có danh mục hệ thống", async () => {
    const user = userEvent.setup();
    const calls = render(["classification"]);
    await user.click(await screen.findByRole("radio", { name: /Tôi chọn danh mục/ }));
    const select = screen.getByLabelText("Chọn danh mục");
    expect(screen.getByRole("option", { name: "Hợp đồng" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Chưa phân loại" })).not.toBeInTheDocument();

    await pickFile(user);
    await user.selectOptions(select, "1");
    submit();
    await screen.findByText("Đã tải lên thành công.");
    const form = sent(calls);
    expect(form.get("category_mode")).toBe("user");
    expect(form.get("category_id")).toBe("1");
  });

  it("phân loại tự động tắt: chỉ có ô chọn danh mục", async () => {
    const user = userEvent.setup();
    const calls = render([]);
    const select = await screen.findByLabelText("Danh mục");
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    await screen.findByRole("option", { name: "Hợp đồng" });
    await pickFile(user);
    await user.selectOptions(select, "1");
    submit();
    await screen.findByText("Đã tải lên thành công.");
    expect(sent(calls).get("category_mode")).toBe("user");
  });
});

describe("UploadPage - cảnh báo tài liệu trùng (v0.23)", () => {
  it("có tài liệu trùng: cảnh báo, chưa tải lên; bấm Vẫn tải lên thì gửi", async () => {
    const user = userEvent.setup();
    const calls = render([], [DUP]);
    await screen.findByRole("option", { name: "Hợp đồng" });
    await pickFile(user);
    await user.selectOptions(screen.getByLabelText("Danh mục"), "1");
    submit();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Có thể trùng với 1 tài liệu đã có");
    expect(alert).toHaveTextContent("trùng nội dung file, trùng tiêu đề");
    const check = calls.find((c) => c.url === "/api/documents/duplicates");
    expect(check?.body).toMatchObject({ title: "a" }); // tiêu đề trống -> tên file
    expect(sent(calls)).toBeUndefined();
    expect(screen.getByRole("button", { name: /Tải lên/ })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Vẫn tải lên" }));
    await screen.findByText("Đã tải lên thành công.");
    expect(sent(calls).get("category_id")).toBe("1");
  });

  it("Hủy: bỏ cảnh báo, không tải lên", async () => {
    const user = userEvent.setup();
    const calls = render([], [DUP]);
    await screen.findByRole("option", { name: "Hợp đồng" });
    await pickFile(user);
    await user.selectOptions(screen.getByLabelText("Danh mục"), "1");
    submit();
    await screen.findByRole("alert");
    await user.click(screen.getByRole("button", { name: "Hủy" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(sent(calls)).toBeUndefined();
  });
});

describe("UploadPage - gộp nhiều file (FR-16)", () => {
  it("chọn nhiều file, đổi thứ tự rồi gửi files[] theo đúng thứ tự", async () => {
    const user = userEvent.setup();
    const calls = render([]);
    const input = await screen.findByLabelText("File");
    await user.upload(input, [
      new File(["a"], "a.png", { type: "image/png" }),
      new File(["b"], "b.png", { type: "image/png" }),
    ]);
    expect(screen.getByText(/Gộp 2 file thành một tài liệu PDF/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Đưa b.png lên" }));
    await user.selectOptions(screen.getByLabelText("Danh mục"), "1");
    submit();
    const form = await vi.waitFor(() => {
      const f = sent(calls);
      if (!f) throw new Error("chưa gửi");
      return f;
    });
    expect(form.get("file")).toBeNull();
    expect((form.getAll("files") as File[]).map((f) => f.name)).toEqual(["b.png", "a.png"]);
  });
});

describe("UploadPage - chọn nhầm file (BUG-16)", () => {
  it("một file vẫn có nút bỏ; file không hỗ trợ bị từ chối ngay, không cộng vào danh sách", async () => {
    const user = userEvent.setup({ applyAccept: false });
    render([]);
    await screen.findByLabelText("File");
    await user.upload(screen.getByLabelText("File"), new File(["MZ"], "TEST_file.exe"));
    expect(screen.getByRole("alert")).toHaveTextContent("Không nhận TEST_file.exe");
    expect(screen.queryByText(/Gộp/)).toBeNull();

    await pickFile(user);
    await user.click(screen.getByRole("button", { name: "Bỏ a.pdf" }));
    expect(screen.queryByText(/a\.pdf/)).toBeNull();
  });
});
