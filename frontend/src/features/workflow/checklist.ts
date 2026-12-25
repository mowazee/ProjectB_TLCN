/** Các mục kiểm tra khi duyệt/xuất bản hàng loạt (FR-20) và khi xuất bản lại tài liệu đã sửa sau hủy xuất bản (BUG-47);
 *  khớp CHECKLIST ở máy chủ. */
export const CHECKLIST = [
  { id: "validity", label: "Hiệu lực của tài liệu đã đúng" },
  { id: "physical_copy", label: "Vị trí bản cứng (hoặc Kho chung) đã đúng" },
  { id: "extraction", label: "Kết quả OCR và trường trích xuất đã kiểm tra" },
  { id: "metadata", label: "Danh mục, tiêu đề, số hiệu đã đúng" },
] as const;
