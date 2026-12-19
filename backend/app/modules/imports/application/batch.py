"""UC-23 Bulk import (P2-08), include UC-01 cho từng file.

API: kiểm quyền/giới hạn -> lưu file thô vào vùng tạm private (imports/<batch>/) -> job BULK_IMPORT.
Worker: giải nén an toàn -> mỗi file đi qua đúng luồng upload của lõi (kiểm tra như FR-03, tạo job
OCR riêng) -> báo cáo từng file trong processing_jobs.result. File lỗi không làm hỏng cả lô.

Worker tự thử lại sau lỗi tạm thời không tạo trùng: trạng thái từng file nằm trong job.result và được ghi CÙNG
transaction với tài liệu tạo ra (create_document_from_bytes commit cả hai), nên file đã nhập sẽ được bỏ qua.

v0.21.2 (BR-25): chỉ file nhập thành công được lưu (thành tài liệu); file lỗi chỉ ghi trạng thái trong báo cáo lô.
Vùng tạm imports/<batch>/ (file thô người dùng gửi) bị xóa khi lô kết thúc, kể cả kết thúc vì lỗi; tác vụ định kỳ
cleanup_staging dọn phần còn sót (worker chết, job bị đánh dấu lỗi từ nơi khác). Người dùng không Chạy lại/Dừng được
job nhập hàng loạt: muốn nhập lại thì tải lô lên lần nữa.

Danh mục (D-10 mở rộng cho P2-08): cả lô chọn "Danh mục gợi ý" (category_mode = auto: mỗi tài liệu vào "Chưa phân
loại", job CLASSIFY tự áp dụng sau OCR) hoặc một danh mục cụ thể. manifest.csv có thể ghi đè từng file: cột title,
category (mã danh mục) và document_code (số hiệu). Mã danh mục sai/ngừng dùng chỉ làm lỗi file đó. Tài liệu từ lô
không gửi thông báo phân loại riêng từng tài liệu (tránh hàng trăm thông báo): một thông báo khi xong lô, kết quả
danh mục từng file xem ở báo cáo lô.

v0.14: manifest.csv là cách khai báo lô duy nhất và bắt buộc (bỏ quy ước thư mục và metadata.csv): mỗi dòng là một
bộ hồ sơ (file chính + tài liệu đi kèm FR-15, imports/domain/bundles.py); dòng sai chỉ làm lỗi bộ đó.
"""

import logging
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any, BinaryIO

from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.categories.application import manage as categories
from app.modules.documents.application import queries as documents
from app.modules.documents.application import validity
from app.modules.documents.application.attachments import IncomingFile
from app.modules.documents.application.duplicates import find_duplicates
from app.modules.documents.application.upload import create_document_from_bytes, merge_files
from app.modules.imports.domain.archive import MANIFEST_NAME, ArchiveError, Budget, Entry, expand_batch
from app.modules.imports.domain.bundles import Bundle, group
from app.modules.jobs.application import queries as jobs
from app.modules.jobs.application.create import create_job
from app.modules.jobs.domain.model import JobError
from app.modules.users.application.queries import get_principal
from app.shared.config import settings
from app.shared.context import Principal, RequestContext
from app.shared.db import SessionLocal
from app.shared.errors import AppError, NotFoundError, PayloadTooLargeError, PermissionDeniedError, UnprocessableError
from app.shared.notify import get_notifier
from app.shared.storage import get_storage

logger = logging.getLogger(__name__)
KIND = "BULK_IMPORT"
PREFIX = "imports"
# Vùng tạm không thuộc lô nào đang chạy và cũ hơn ngưỡng này thì bị dọn (chừa thời gian cho request đang lưu file)
STAGING_GRACE_SECONDS = 3600


@dataclass
class StagedFile:
    name: str
    stream: BinaryIO


def _budget() -> Budget:
    return Budget(settings.IMPORT_MAX_FILES, settings.IMPORT_MAX_TOTAL_MB * 1024 * 1024, settings.IMPORT_MAX_ZIP_RATIO)


def start_import(
    db: Session,
    principal: Principal,
    *,
    files: list[StagedFile],
    category_id: int | None,
    is_handwritten: bool,
    ctx: RequestContext,
    category_mode: str = "user",
) -> Any:
    if not principal.has_any("OFFICER", "ADMIN"):
        raise PermissionDeniedError("Bạn không có quyền bulk import")
    if not files:
        raise UnprocessableError("Chưa chọn file", fields={"files": "required"})
    if len(files) > settings.IMPORT_MAX_FILES:
        raise PayloadTooLargeError(f"Lô vượt quá {settings.IMPORT_MAX_FILES} file", code="TOO_MANY_FILES")
    names = [(f.name or "").lower() for f in files]
    if MANIFEST_NAME not in names and not any(n.endswith(".zip") for n in names):
        raise UnprocessableError(
            "Lô phải có manifest.csv khai báo các file cần nhập (tải kèm, đặt ở gốc file ZIP hoặc trong "
            "thư mục được nén)",
            code="MANIFEST_REQUIRED",
            fields={"files": "manifest_required"},
        )
    if category_mode == "auto":
        if "classification" not in settings.enabled_features:
            raise UnprocessableError(
                "Danh mục gợi ý cần bật tính năng phân loại tự động (P2-05)",
                code="CATEGORY_MODE_UNAVAILABLE",
                fields={"category_mode": "unavailable"},
            )
        category_id = None
    else:
        if category_id is None:
            raise UnprocessableError("Hãy chọn danh mục", code="CATEGORY_REQUIRED", fields={"category_id": "required"})
        categories.require_active(db, category_id)
    batch = uuid.uuid4().hex
    storage = get_storage()
    limit = settings.IMPORT_MAX_TOTAL_MB * 1024 * 1024
    total = 0
    staged: list[dict[str, str]] = []
    try:
        for i, f in enumerate(files):
            data = bytearray()
            while chunk := f.stream.read(1024 * 1024):
                data.extend(chunk)
                total += len(chunk)
                if total > limit:
                    raise PayloadTooLargeError("Tổng dung lượng lô vượt giới hạn", code="BATCH_TOO_LARGE")
            name = f.name or f"file{i}"
            key = f"{PREFIX}/{batch}/{i:04d}"
            storage.save_bytes(key, bytes(data))
            staged.append({"key": key, "name": name})
        job = create_job(
            db,
            kind=KIND,
            document_id=None,
            queue="default",
            payload={
                "user_id": str(principal.id),
                "category_mode": category_mode,
                "category_id": category_id,
                "is_handwritten": is_handwritten,
                "batch": batch,
                "files": staged,
            },
        )
        record(
            db,
            action="bulk_import",
            module="imports",
            actor_id=principal.id,
            ctx=ctx,
            entity_type="job",
            entity_id=job.id,
            after={
                "files": [s["name"] for s in staged],
                "category_mode": category_mode,
                "category_id": category_id,
                "bytes": total,
            },
        )
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_prefix(f"{PREFIX}/{batch}")
        raise
    return job


def _unique_keys(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for n in names:
        seen[n] = seen.get(n, 0) + 1
        out.append(n if seen[n] == 1 else f"{n}#{seen[n]}")
    return out


_BAD_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


def _merged_name(title: str | None, fallback: str) -> str:
    """Tên file PDF sau khi gộp: theo cột title của manifest; title trống thì theo tên file đầu tiên (fallback)."""
    base = _BAD_NAME_CHARS.sub(" ", (title or "").strip()).strip(" .")[:200]
    return f"{base}.pdf" if base else fallback


def _file_category(db: Session, row: dict[str, str], p: dict[str, Any]) -> tuple[str, int | None]:
    """(category_mode, category_id) cho một file: cột category của manifest.csv ưu tiên hơn cấu hình cả lô."""
    code = row.get("category", "").strip()
    if code:
        cid = categories.id_by_code(db, code)
        if cid is None:
            raise UnprocessableError(
                f"Không có danh mục mã '{code}' (cột category của manifest.csv)", code="CATEGORY_NOT_FOUND"
            )
        return "user", cid  # ngừng dùng / danh mục hệ thống: create_document_from_bytes báo lỗi riêng file này
    if p.get("category_mode") == "auto":
        return "auto", None
    return "user", int(p["category_id"])


def run_import(ctx: Any) -> None:
    db: Session = ctx.db
    p = ctx.payload
    storage = get_storage()
    principal = get_principal(db, uuid.UUID(p["user_id"]))
    if principal is None:
        _discard_staging(p)  # lỗi không thử lại: lô kết thúc, không giữ file
        raise JobError("USER_INACTIVE", "Người tạo lô không còn hoạt động")
    try:
        raw = [(f["name"], storage.read_bytes(f["key"])) for f in p.get("files", [])]
    except AppError as exc:
        _discard_staging(p)
        raise JobError("FILE_NOT_FOUND", "Không đọc được file của lô") from exc
    try:
        expanded = expand_batch(raw, _budget())
        bundles, loose = group(expanded.entries, expanded.manifest)
    except ArchiveError as exc:
        _discard_staging(p)
        raise JobError(exc.code, str(exc)) from exc

    job_ctx = RequestContext(ip_address=None, user_agent="bulk-import", request_id=f"import:{ctx.job_id}")
    work: list[Bundle] = bundles + [
        Bundle(key=e.name, main=[e], error_code=e.error_code, error_message=e.error_message) for e in loose
    ]
    keys = _unique_keys([b.key for b in work])
    state: dict[str, dict[str, Any]] = dict((ctx.job.result or {}).get("files_state", {}))
    total = len(work)

    def save(key: str, value: dict[str, Any]) -> None:
        state[key] = value
        ctx.set_result({"files_state": dict(state), "total": total})

    for n, (key, item) in enumerate(zip(keys, work, strict=True), start=1):
        if state.get(key, {}).get("status") in ("imported", "importing"):
            continue  # đã nhập ở lần chạy trước
        if item.error_code:
            save(key, {"status": "error", "code": item.error_code, "message": item.error_message})
        else:
            # Đánh dấu "importing" trong cùng transaction tạo tài liệu: lỗi thì rollback cả hai
            save(key, {"status": "importing"})
            first: Entry = item.main[0]
            row = item.row
            try:
                mode, category_id = _file_category(db, row, p)
                declared = (  # FR-19 (v0.14): cột validity, valid_until tùy chọn; sai -> lỗi riêng bộ này
                    validity.validate(row["validity"], row.get("valid_until")) if row.get("validity") else None
                )
                if len(item.main) > 1:  # FR-16: file_name liệt kê nhiều file -> gộp một PDF theo thứ tự khai báo
                    data, filename = merge_files([(e.filename, e.data or b"") for e in item.main])
                    filename = _merged_name(row.get("title"), filename)
                else:
                    data, filename = first.data or b"", first.filename
                doc, ocr_job = create_document_from_bytes(
                    db,
                    principal,
                    data=data,
                    filename=filename,
                    title=row.get("title") or None,
                    category_id=category_id,
                    category_mode=mode,
                    document_code=row.get("document_code") or None,
                    is_handwritten=bool(p.get("is_handwritten")),
                    ctx=job_ctx,
                    audit_action="import_document",
                    origin={"import_job_id": str(ctx.job_id)},
                    merged_files=len(item.main) if len(item.main) > 1 else None,
                    attachments=[IncomingFile(a.filename, a.data or b"") for a in item.attachments],
                )
                if declared:
                    validity.set_initial(db, doc, *declared, actor_id=principal.id, ctx=job_ctx)
                # v0.23: chỉ cảnh báo trong báo cáo lô, tài liệu vẫn được nhập
                dups = find_duplicates(db, principal, sha256=doc.file_sha256, title=doc.title, exclude_id=doc.id)
            except AppError as exc:
                state.pop(key, None)  # đã bị rollback cùng transaction
                save(key, {"status": "error", "code": exc.code, "message": exc.message})
            else:
                save(
                    key,
                    {
                        "status": "imported",
                        "document_id": str(doc.id),
                        "job_id": str(ocr_job.id),
                        "attachments": len(item.attachments),
                        **(
                            {"duplicates": [{"id": str(d.id), "title": d.title, "matches": d.matches} for d in dups]}
                            if dups
                            else {}
                        ),
                    },
                )
        ctx.progress(round(n * 100 / max(total, 1)))

    imported = sum(1 for v in state.values() if v.get("status") in ("imported", "importing"))
    errors = sum(1 for v in state.values() if v.get("status") == "error")
    ctx.set_result({"files_state": dict(state), "total": total, "imported": imported, "errors": errors, "order": keys})
    message = f"{imported}/{total} file đã nhập" + (f", {errors} lỗi" if errors else "")
    if p.get("category_mode") == "auto":
        message += ". Danh mục được tự chọn sau khi OCR xong, xem kết quả từng file ở báo cáo lô"
    get_notifier().notify(
        db,
        [principal.id],
        title="Nhập hàng loạt xong",
        message=message,
        type="import.done",
        link_url=f"/imports/{ctx.job_id}",
    )
    _discard_staging(p)  # xong lô: xóa vùng tạm


def _discard_staging(payload: dict[str, Any]) -> None:
    batch = payload.get("batch")
    if batch:
        get_storage().delete_prefix(f"{PREFIX}/{batch}")


def cleanup_staging() -> int:
    """Celery beat (BR-25): xóa vùng tạm imports/<batch>/ của lô đã kết thúc (thành công, lỗi, job đã bị dọn khỏi
    hàng đợi) hoặc không thuộc lô nào. Giữ lô đang chờ/đang chạy/chờ thử lại và thư mục mới tạo dưới
    STAGING_GRACE_SECONDS (request tải lên có thể chưa commit job)."""
    storage = get_storage()
    folders = storage.subfolders(PREFIX)
    if not folders:
        return 0
    with SessionLocal() as db:
        active = {str(p.get("batch")) for p in jobs.active_payloads(db, KIND)}
    cutoff = time.time() - STAGING_GRACE_SECONDS
    removed = 0
    for name, modified in folders.items():
        if name in active or modified > cutoff:
            continue
        storage.delete_prefix(f"{PREFIX}/{name}")
        removed += 1
    if removed:
        logger.info("Đã dọn %d vùng tạm nhập hàng loạt", removed)
    return removed


def get_report(db: Session, principal: Principal, job_id: uuid.UUID) -> dict[str, Any]:
    job = jobs.get_job(db, job_id)
    if job.kind != KIND:
        raise NotFoundError("Không tìm thấy lô import")
    if not principal.is_admin and (job.payload or {}).get("user_id") != str(principal.id):
        raise PermissionDeniedError("Bạn không có quyền xem lô import này")
    result = job.result or {}
    state = result.get("files_state", {})
    order = result.get("order") or list(state)
    files = [
        {"name": k, **{kk: vv for kk, vv in state[k].items() if kk != "status"}, "status": state[k].get("status")}
        for k in order
        if k in state
    ]
    # Danh mục hiện tại của từng tài liệu (đổi sau khi OCR + tự phân loại xong, D-10)
    briefs = documents.document_brief(db, {uuid.UUID(f["document_id"]) for f in files if f.get("document_id")})
    cat_names = categories.names(db, {b["category_id"] for b in briefs.values() if b.get("category_id")})
    for f in files:
        brief = briefs.get(uuid.UUID(f["document_id"])) if f.get("document_id") else None
        if brief:
            f["category_name"] = cat_names.get(brief["category_id"])
            f["category_source"] = brief["category_source"]
    return {
        "job": job,
        "total": result.get("total", len((job.payload or {}).get("files", []))),
        "imported": result.get("imported", sum(1 for f in files if f["status"] in ("imported", "importing"))),
        "errors": result.get("errors", sum(1 for f in files if f["status"] == "error")),
        "files": files,
    }
