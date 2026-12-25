import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";

/** BUG-61: bộ lọc lưu trên URL (giữ khi F5, Back/Forward, chia sẻ link). Giá trị mặc định không ghi lên URL;
 * đổi bộ lọc dùng replace để không làm dài lịch sử trình duyệt. Khóa ngoài `defaults` trên URL được giữ nguyên. */
export function useUrlFilters<T extends Record<string, string>>(defaults: T): [T, (patch: Partial<T>) => void] {
  const [params, setParams] = useSearchParams();
  const key = JSON.stringify(defaults);
  const values = useMemo(() => {
    const d = JSON.parse(key) as T;
    const out = { ...d };
    for (const k of Object.keys(d) as (keyof T & string)[]) {
      const v = params.get(k);
      if (v !== null) out[k] = v as T[typeof k];
    }
    return out;
  }, [params, key]);
  const set = useCallback(
    (patch: Partial<T>) => {
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          const d = JSON.parse(key) as T;
          for (const [k, v] of Object.entries(patch)) {
            if (v === undefined || v === d[k]) next.delete(k);
            else next.set(k, String(v));
          }
          return next;
        },
        { replace: true },
      );
    },
    [setParams, key],
  );
  return [values, set];
}
