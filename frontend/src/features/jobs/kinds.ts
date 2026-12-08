/** BR-25 (v0.21.2): chỉ job OCR, trích xuất trường, gợi ý danh mục được Chạy lại/Dừng. Nhập hàng loạt và email không:
 * muốn nhập lại thì tải lô lên lần nữa. Backend kiểm cùng danh sách (jobs/domain/model.py CONTROLLABLE_KINDS). */
const CONTROLLABLE_KINDS = new Set(["OCR", "EXTRACT", "CLASSIFY"]);

export function isControllable(kind: string): boolean {
  return CONTROLLABLE_KINDS.has(kind);
}
