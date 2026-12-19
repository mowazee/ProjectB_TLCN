/** v0.23: tên tài liệu rút gọn ở danh sách, bảng, hộp thoại: tối đa 2 dòng, mỗi dòng tối đa 50 ký tự (kể cả khoảng
 *  trắng), ngắt theo từ; dài hơn thì dòng cuối kết thúc bằng "…". Rê chuột xem tên đầy đủ; trang chi tiết hiện đủ. */

export const TITLE_LINE_CHARS = 50;
export const TITLE_MAX_LINES = 2;

/** Chia tiêu đề thành tối đa `maxLines` dòng ≤ `lineChars` ký tự, ngắt theo từ; từ dài hơn một dòng (vd. "aaaa...")
 *  bị cắt cứng. Còn chữ chưa hiện thì dòng cuối kết thúc bằng "…" (vẫn ≤ lineChars ký tự). */
export function titleLines(title: string, lineChars = TITLE_LINE_CHARS, maxLines = TITLE_MAX_LINES): string[] {
  const tokens: string[] = [];
  for (const word of title.split(/\s+/).filter(Boolean)) {
    for (let i = 0; i < word.length; i += lineChars) tokens.push(word.slice(i, i + lineChars));
  }
  const lines: string[] = [];
  let current = "";
  let truncated = false;
  for (const token of tokens) {
    const candidate = current ? `${current} ${token}` : token;
    if (candidate.length <= lineChars) {
      current = candidate;
      continue;
    }
    lines.push(current);
    current = token;
    if (lines.length === maxLines) {
      truncated = true;
      break;
    }
  }
  if (!truncated && current) lines.push(current);
  if (truncated) {
    const last = lines[maxLines - 1];
    lines[maxLines - 1] = `${(last.length >= lineChars ? last.slice(0, lineChars - 1) : last).trimEnd()}…`;
  }
  return lines;
}

/** Một dòng văn bản (tiêu đề hộp thoại, confirm): tối đa 2 × 50 ký tự rồi "…". */
export function shortTitle(title: string, max = TITLE_LINE_CHARS * TITLE_MAX_LINES): string {
  const t = title.replace(/\s+/g, " ").trim();
  return t.length <= max ? t : `${t.slice(0, max - 1).trimEnd()}…`;
}

export function DocTitle({ title, className }: { title: string | null | undefined; className?: string }) {
  if (!title) return <span className={className}>—</span>;
  const lines = titleLines(title);
  return (
    <span className={className ? `doc-title ${className}` : "doc-title"} title={title}>
      {lines.map((l, i) => (
        <span key={i} className="doc-title-line">
          {l}
          {i < lines.length - 1 ? " " : ""}
        </span>
      ))}
    </span>
  );
}
