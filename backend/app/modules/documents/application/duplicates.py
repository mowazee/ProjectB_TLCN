"""v0.23: cảnh báo tài liệu trùng (chỉ cảnh báo, vẫn cho tải lên).

Trùng file: cùng mã SHA-256 của file gốc (tính khi tải lên; file cũ được tính dần bởi tác vụ định kỳ). Trùng tiêu đề:
cùng tiêu đề sau khi bỏ khoảng trắng đầu/cuối, không phân biệt hoa thường. Chỉ so trong phạm vi tài liệu người dùng
được xem (không lộ tài liệu của phòng ban khác) và bỏ qua tài liệu trong thùng rác.
"""

import hashlib
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.documents.application.queries import _scope_clause
from app.modules.documents.domain.lifecycle import LifecycleStatus
from app.modules.documents.infrastructure.models import Document
from app.shared.context import Principal
from app.shared.db import SessionLocal
from app.shared.storage import get_storage

log = logging.getLogger(__name__)

MAX_RESULTS = 5
BACKFILL_BATCH = 50


def file_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _norm(title: str) -> str:
    return " ".join(title.split()).lower()


def _escape_like(word: str) -> str:
    return word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@dataclass
class Duplicate:
    id: uuid.UUID
    title: str
    approval_status: str
    created_at: datetime
    matches: list[str] = field(default_factory=list)  # "file" và/hoặc "title"


def find_duplicates(
    db: Session,
    principal: Principal,
    *,
    sha256: str | None,
    title: str | None,
    exclude_id: uuid.UUID | None = None,
) -> list[Duplicate]:
    sha = (sha256 or "").lower() or None
    norm = _norm(title or "") or None
    if not sha and not norm:
        return []
    conds = []
    if sha:
        conds.append(Document.file_sha256 == sha)
    if norm:
        # Lọc sơ bộ bằng SQL: các từ theo đúng thứ tự, giữa các từ là khoảng trắng bất kỳ ("hợp%đồng%abc"); lọc lại
        # chính xác bằng _norm bên dưới (gộp khoảng trắng, không phân biệt hoa thường)
        pattern = "%".join(_escape_like(w) for w in norm.split())
        conds.append(func.lower(Document.title).like(pattern, escape="\\"))
    stmt = select(Document).where(
        _scope_clause(principal), Document.lifecycle_status == LifecycleStatus.ACTIVE, or_(*conds)
    )
    if exclude_id is not None:
        stmt = stmt.where(Document.id != exclude_id)
    out = []
    for doc in db.scalars(stmt.order_by(Document.created_at.desc()).limit(MAX_RESULTS * 2)):
        matches = []
        if sha and doc.file_sha256 == sha:
            matches.append("file")
        if norm and _norm(doc.title) == norm:
            matches.append("title")
        if matches:
            out.append(Duplicate(doc.id, doc.title, str(doc.approval_status), doc.created_at, matches))
    return out[:MAX_RESULTS]


def backfill_file_hashes() -> dict[str, int]:
    """Beat (idempotent): tính mã băm cho file gốc tải lên trước v0.23, mỗi lượt BACKFILL_BATCH tài liệu. File thiếu
    trong kho thì bỏ qua (ghi log), lượt sau không thử lại vô hạn vì đánh dấu chuỗi rỗng."""
    done = missing = 0
    with SessionLocal() as db:
        docs = db.scalars(select(Document).where(Document.file_sha256.is_(None)).limit(BACKFILL_BATCH)).all()
        storage = get_storage()
        for doc in docs:
            try:
                doc.file_sha256 = file_sha256(storage.read_bytes(doc.storage_key))
                done += 1
            except Exception:  # kho thiếu file / lỗi đọc: không chặn các tài liệu khác
                log.warning("backfill_file_hashes: không đọc được file của tài liệu %s", doc.id)
                doc.file_sha256 = ""
                missing += 1
        db.commit()
    return {"hashed": done, "missing": missing}
