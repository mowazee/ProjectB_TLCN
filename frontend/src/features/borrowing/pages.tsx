import { Archive, BookOpenCheck } from "lucide-react";
import { useState, type FormEvent } from "react";

import { DateInput } from "@/shared/components/DateInput";
import type { StorageLocation } from "@/shared/api/types";
import {
  Badge,
  EmptyState,
  ErrorBox,
  Field,
  Loading,
  Modal,
  PageHeader,
  Pagination,
  fieldErrors,
} from "@/shared/components/ui";
import { useUrlFilters } from "@/shared/hooks/useUrlFilters";
import { localIsoDate } from "@/shared/lib/format";
import { useSession } from "@/shared/session";
import { DEFAULT_PAGE_SIZE, parsePageSize } from "@/shared/lib/pageSize";
import type { DocumentSlotProps } from "@/shared/types/feature";

import {
  useBorrowMutations,
  useBorrows,
  useDocLocation,
  useLocations,
  useSaveLocation,
  useSetDocLocation,
} from "./api";
import { BorrowTable } from "./BorrowTable";

/** UC-11, UC-16 (P2-07): danh sách yêu cầu mượn; Kiểm duyệt thấy yêu cầu trong phạm vi, người khác thấy của mình. */
export function BorrowRequestsPage() {
  const { hasRole } = useSession();
  // BUG-61: bộ lọc lưu trên URL, F5 không mất
  const [f, setF] = useUrlFilters({
    page: "1",
    page_size: "20",
    status: "",
    overdue: "",
    mine: hasRole("APPROVER") ? "" : "1",
  });
  const page = Math.max(1, Number(f.page) || 1);
  const size = parsePageSize(f.page_size);
  const setPage = (p: number) => setF({ page: String(p) });
  const status = f.status;
  const overdue = f.overdue === "1";
  const mine = f.mine === "1" || !hasRole("APPROVER");
  const list = useBorrows({ page, page_size: size, status, overdue, mine });
  return (
    <div>
      <PageHeader
        icon={BookOpenCheck}
        title="Mượn hồ sơ"
        subtitle="Tạo yêu cầu mượn từ trang chi tiết tài liệu (tab “Mượn hồ sơ”)."
      />
      <div className="row" style={{ marginBottom: 12 }}>
        <select
          className="select"
          style={{ maxWidth: 200 }}
          value={status}
          onChange={(e) => setF({ status: e.target.value, page: "1" })}
          aria-label="Trạng thái"
        >
          <option value="">Mọi trạng thái</option>
          <option value="pending">Chờ duyệt</option>
          <option value="approved">Đang mượn</option>
          <option value="rejected">Từ chối</option>
          <option value="returned">Đã trả</option>
        </select>
        <label className="row">
          <input
            type="checkbox"
            checked={overdue}
            onChange={(e) => setF({ overdue: e.target.checked ? "1" : "", page: "1" })}
          />{" "}
          Chỉ quá hạn
        </label>
        {hasRole("APPROVER") && (
          <label className="row">
            <input
              type="checkbox"
              checked={mine}
              onChange={(e) => setF({ mine: e.target.checked ? "1" : "", page: "1" })}
            />{" "}
            Chỉ yêu cầu của tôi
          </label>
        )}
      </div>
      <ErrorBox error={list.error} />
      {list.isPending ? (
        <Loading />
      ) : !list.data?.items.length ? (
        <EmptyState>Không có yêu cầu mượn.</EmptyState>
      ) : (
        <>
          <BorrowTable items={list.data.items} />
          <Pagination
            page={page}
            pageSize={size}
            total={list.data.total}
            onChange={setPage}
            onPageSizeChange={(n) => setF({ page_size: String(n), page: "1" })}
          />
        </>
      )}
    </div>
  );
}

const PURPOSE_MAX = 500; // BUG-51: khớp giới hạn máy chủ

/** Tab trên tài liệu: vị trí bản cứng + tạo yêu cầu mượn + các yêu cầu của hồ sơ. */
export function BorrowTab({ document }: DocumentSlotProps) {
  const location = useDocLocation(document.id);
  const locations = useLocations();
  const setLocation = useSetDocLocation(document.id);
  const { create } = useBorrowMutations();
  const { hasRole, hasFeature } = useSession();
  const canBorrow = hasRole("OFFICER", "APPROVER"); // FR-12: Người dùng thông thường không mượn hồ sơ
  // D-12: chỉ mượn tài liệu đã xuất bản (khi bật workflow); v0.22: sau xuất bản chỉ Kiểm duyệt viên phòng ban của tài
  // liệu và Admin sửa được vị trí (server kiểm phòng ban)
  const published = !hasFeature("workflow") || document.approval_status === "published";
  const canEditLocation =
    document.can_edit || (document.approval_status === "published" && hasRole("APPROVER", "ADMIN"));
  const [pickedLoc, setPickedLoc] = useState<string | null>(null); // chọn xong bấm Xác nhận mới lưu
  const list = useBorrows({ page: 1, page_size: DEFAULT_PAGE_SIZE, document_id: document.id });
  const today = localIsoDate();
  const [form, setForm] = useState({ from_date: today, to_date: today, purpose: "" });
  const errors = fieldErrors(create.error);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    create.mutate(
      { document_id: document.id, ...form, purpose: form.purpose.trim() || null },
      { onSuccess: () => setForm({ from_date: today, to_date: today, purpose: "" }) },
    );
  };

  if (location.isPending) return <Loading />;
  const loc = location.data?.storage_location ?? null;
  const onLoan = (location.data?.active_loans ?? 0) > 0;
  const pendingCount = location.data?.pending_requests ?? 0;
  const pickedVirtual = !!pickedLoc && !!locations.data?.find((l) => String(l.id) === pickedLoc)?.is_virtual;
  const shownLoc = pickedLoc ?? String(loc?.id ?? "");
  const locChanged = pickedLoc !== null && pickedLoc !== String(loc?.id ?? "");
  return (
    <div className="stack">
      <div className="row">
        <strong>Vị trí bản cứng:</strong>
        {canEditLocation ? (
          <>
            <select
              className="select"
              style={{ maxWidth: 280 }}
              value={shownLoc}
              onChange={(e) => setPickedLoc(e.target.value)}
              aria-label="Vị trí lưu trữ"
              disabled={onLoan}
              title={onLoan ? "Hồ sơ đang được mượn, ghi nhận trả trước khi đổi vị trí" : undefined}
            >
              <option value="">— Chưa khai báo —</option>
              {locations.data?.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.is_virtual ? l.name : `${l.code} - ${l.name}`}
                </option>
              ))}
            </select>
            {locChanged && (
              <>
                <button
                  className="btn btn-primary"
                  disabled={setLocation.isPending || (pickedVirtual && pendingCount > 0)}
                  onClick={() =>
                    setLocation.mutate(pickedLoc ? Number(pickedLoc) : null, { onSuccess: () => setPickedLoc(null) })
                  }
                >
                  Xác nhận vị trí lưu kho mới
                </button>
                <button className="btn" onClick={() => setPickedLoc(null)}>
                  Hủy
                </button>
              </>
            )}
          </>
        ) : (
          <span>{loc ? (loc.is_virtual ? loc.name : `${loc.code} - ${loc.name}`) : "Chưa khai báo"}</span>
        )}
      </div>
      {canEditLocation && onLoan && (
        <p className="muted">
          Hồ sơ đang được mượn (hoặc đã duyệt cho mượn): ghi nhận trả trước khi đổi vị trí lưu kho.
        </p>
      )}
      {locChanged && pickedVirtual && pendingCount > 0 && (
        <p role="alert" style={{ color: "var(--c-danger)" }}>
          Hồ sơ còn {pendingCount} yêu cầu mượn đang chờ duyệt. Hãy duyệt hoặc từ chối các yêu cầu này trước khi chuyển
          sang Kho chung (không có bản cứng).
        </p>
      )}
      {loc?.is_virtual && <p className="muted">Tài liệu không có bản cứng nên không mượn được.</p>}
      {loc && !loc.is_virtual && canBorrow && !published && (
        <p className="muted">Chỉ mượn được tài liệu đã xuất bản.</p>
      )}
      <ErrorBox error={setLocation.error} />
      {loc && !loc.is_virtual && canBorrow && published && (
        <form className="row" onSubmit={submit} style={{ alignItems: "flex-end" }}>
          <Field label="Từ ngày" htmlFor="fd" error={errors.from_date}>
            <DateInput
              id="fd"
              value={form.from_date}
              min={today}
              onChange={(v) => setForm({ ...form, from_date: v })}
              required
            />
          </Field>
          <Field label="Đến ngày" htmlFor="td" error={errors.to_date}>
            <DateInput
              id="td"
              value={form.to_date}
              min={form.from_date}
              onChange={(v) => setForm({ ...form, to_date: v })}
              required
            />
          </Field>
          <div className="grow">
            <Field label="Mục đích" htmlFor="pp">
              <input
                id="pp"
                className="input"
                maxLength={PURPOSE_MAX}
                value={form.purpose}
                onChange={(e) => setForm({ ...form, purpose: e.target.value })}
              />
            </Field>
          </div>
          <button className="btn btn-primary" type="submit" disabled={create.isPending}>
            Tạo yêu cầu mượn
          </button>
        </form>
      )}
      <ErrorBox error={create.error} />
      {list.data && list.data.items.length > 0 && <BorrowTable items={list.data.items} showDocument={false} />}
    </div>
  );
}

function LocationForm({ loc, onClose }: { loc: StorageLocation | null; onClose: () => void }) {
  const save = useSaveLocation();
  const [name, setName] = useState(loc?.name ?? "");
  const [code, setCode] = useState(loc?.code ?? "");
  const errors = fieldErrors(save.error);
  return (
    <Modal
      title={loc ? "Sửa vị trí lưu trữ" : "Thêm vị trí lưu trữ"}
      onClose={onClose}
      actions={
        <button
          className="btn btn-primary"
          disabled={save.isPending}
          onClick={() => save.mutate({ id: loc?.id, name, code }, { onSuccess: onClose })}
        >
          Lưu
        </button>
      }
    >
      <div className="stack">
        <ErrorBox error={save.error} />
        <Field label="Mã" htmlFor="lc" error={errors.code} hint="Chữ, số, - _ .">
          <input id="lc" className="input" value={code} onChange={(e) => setCode(e.target.value)} />
        </Field>
        <Field label="Tên" htmlFor="ln" error={errors.name}>
          <input id="ln" className="input" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
      </div>
    </Modal>
  );
}

export function StorageLocationsPage() {
  const locations = useLocations();
  const [editing, setEditing] = useState<StorageLocation | null | "new">(null);
  return (
    <div>
      <PageHeader
        icon={Archive}
        title="Kho lưu trữ hồ sơ"
        actions={
          <button className="btn btn-primary" onClick={() => setEditing("new")}>
            + Thêm vị trí
          </button>
        }
      />
      <ErrorBox error={locations.error} />
      {locations.isPending ? (
        <Loading />
      ) : !locations.data?.length ? (
        <EmptyState>Chưa có vị trí lưu trữ.</EmptyState>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Mã</th>
              <th>Tên</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {locations.data.map((l) => (
              <tr key={l.id}>
                <td>{l.code}</td>
                <td>{l.name}</td>
                <td>
                  {l.is_virtual ? (
                    <Badge tone="info">Hệ thống</Badge>
                  ) : (
                    <button className="btn btn-sm" onClick={() => setEditing(l)}>
                      Sửa
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {editing && <LocationForm loc={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </div>
  );
}
