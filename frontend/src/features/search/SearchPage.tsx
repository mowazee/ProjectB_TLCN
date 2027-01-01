import { Search } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { api } from "@/shared/api/client";
import { parsePageSize } from "@/shared/lib/pageSize";
import type { PageHit, Paged, SearchHit } from "@/shared/api/types";
import { DocTitle } from "@/shared/components/DocTitle";
import { Badge, EmptyState, ErrorBox, Loading, PageHeader, Pagination } from "@/shared/components/ui";
import { useCategories } from "@/shared/hooks/useCategories";
import { ValidityBadge } from "@/shared/components/validity";
import { useDebounce } from "@/shared/hooks/useDebounce";

import s from "./search.module.css";

/** Đoạn trích với vùng khớp được đánh dấu bằng <mark> (vẫn render như text, không chèn HTML). */
/** BUG-13: máy chủ nhận từ khóa tối đa 200 ký tự; chặn ngay ở ô nhập thay vì báo "Dữ liệu không hợp lệ". */
const Q_MAX = 200;

export function Snippet({ hit }: { hit: PageHit }) {
  const { snippet, match_start: a, match_end: b } = hit;
  if (a < 0 || b <= a || b > snippet.length) return <span>{snippet}</span>;
  return (
    <span>
      {snippet.slice(0, a)}
      <mark>{snippet.slice(a, b)}</mark>
      {snippet.slice(b)}
    </span>
  );
}

export function SearchPage() {
  const [params, setParams] = useSearchParams();
  const [input, setInput] = useState(params.get("q") ?? "");
  const q = useDebounce(input.trim(), 400);
  const page = Number(params.get("page") ?? 1);
  const size = parsePageSize(params.get("page_size"));
  const categoryId = params.get("category_id") ?? "";
  const showExpired = params.get("include_expired") !== "0"; // FR-19: v0.21.3 mặc định hiện tài liệu hết hiệu lực
  const categories = useCategories();

  useEffect(() => {
    const next = new URLSearchParams(params);
    if (q) next.set("q", q);
    else next.delete("q");
    if (q !== (params.get("q") ?? "")) next.delete("page");
    if (next.toString() !== params.toString()) setParams(next, { replace: true });
  }, [q, params, setParams]);

  const result = useQuery({
    queryKey: ["search", q, page, size, categoryId, showExpired],
    enabled: q.length > 0,
    queryFn: () =>
      api<Paged<SearchHit>>("/api/search", {
        query: {
          q,
          page,
          page_size: size,
          category_id: categoryId || undefined,
          include_expired: showExpired ? undefined : false,
        },
      }),
    placeholderData: (prev) => prev,
  });

  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next, { replace: true });
  };

  return (
    <div>
      <PageHeader
        icon={Search}
        title="Tìm kiếm nội dung"
        subtitle="Tìm trên text đã OCR/đã sửa, không phân biệt dấu và hoa thường."
      />
      <div className={s.bar}>
        <input
          className="input"
          type="search"
          placeholder="Nhập từ khóa, ví dụ: nghiệm thu công trình"
          maxLength={Q_MAX}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          aria-label="Từ khóa"
        />
        <select
          className="select"
          value={categoryId}
          onChange={(e) => setParam("category_id", e.target.value)}
          aria-label="Danh mục"
        >
          <option value="">Mọi danh mục</option>
          {categories.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <label className="row">
          <input
            type="checkbox"
            checked={showExpired}
            onChange={(e) => setParam("include_expired", e.target.checked ? "" : "0")}
          />
          Hiện tài liệu hết hiệu lực
        </label>
      </div>
      {input.length >= Q_MAX && (
        <p className="muted" role="status">
          Từ khóa tối đa {Q_MAX} ký tự.
        </p>
      )}
      <ErrorBox error={result.error} />
      {!q ? (
        <EmptyState>Nhập từ khóa để tìm kiếm.</EmptyState>
      ) : result.isPending ? (
        <Loading />
      ) : result.error ? null : !result.data?.items.length ? (
        // BUG-13: từ khóa dài không làm vỡ trang (xuống dòng ở bất kỳ ký tự nào); có lỗi thì chỉ hiện lỗi
        <EmptyState>
          <span style={{ overflowWrap: "anywhere" }}>Không tìm thấy kết quả cho “{q}”.</span>
        </EmptyState>
      ) : (
        <>
          <div className="stack">
            {result.data.items.map((hit) => (
              <div key={hit.document_id} className="card">
                <div className="row">
                  <Link to={`/documents/${hit.document_id}`} className={s.title}>
                    <DocTitle title={hit.title} />
                  </Link>
                  <span className="muted">{hit.category_name}</span>
                  {hit.pages.length > 0 && <span className="muted">· {hit.pages.length} trang khớp</span>}
                  {hit.title_match && <Badge tone="info">Khớp tên tài liệu</Badge>}
                  {hit.code_match && <Badge tone="info">Khớp số, ký hiệu</Badge>}
                  {hit.validity_status && hit.validity_status !== "unspecified" && (
                    <ValidityBadge
                      status={hit.validity_status}
                      validUntil={hit.valid_until}
                      expiresInDays={hit.expires_in_days}
                    />
                  )}
                </div>
                <ul className={s.pages}>
                  {hit.pages.map((p) => (
                    <li key={p.page_number}>
                      <Link to={`/documents/${hit.document_id}/pages/${p.page_number}?q=${encodeURIComponent(q)}`}>
                        Trang {p.page_number}
                      </Link>
                      : <Snippet hit={p} />
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
          <Pagination
            page={result.data.page}
            pageSize={size}
            total={result.data.total}
            onChange={(p) => setParam("page", String(p))}
            onPageSizeChange={(n) => setParam("page_size", String(n))}
          />
        </>
      )}
    </div>
  );
}
