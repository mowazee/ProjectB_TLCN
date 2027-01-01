"""UC-04 Tìm kiếm (FR-06): trên text hiệu lực, trong visible_document_ids(user), nhóm theo tài liệu.

Từ v0.13 tìm theo nội dung khớp cả tên tài liệu (không phân biệt hoa thường, dấu): tài liệu chỉ khớp tên
có pages rỗng và title_match; tài liệu khớp cả tên lẫn nội dung xếp trước.
v1.0.0: BUG-54 tìm theo TỪNG TỪ (mọi từ đều có, không cần đúng thứ tự) - tài liệu có cả cụm khớp nguyên văn xếp
trước; BUG-55 khớp cả số, ký hiệu (code_match).
"""

import uuid
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.modules.documents.application.queries import document_brief, document_search_keys, visible_document_ids
from app.modules.documents.application.validity import today
from app.modules.documents.domain.validity import effective_status, expires_in_days
from app.modules.jobs.application.queries import latest_status_subquery
from app.modules.search.domain.normalize import fold, nfc, normalize_query
from app.modules.search.infrastructure.tables import document_pages, ocr_corrections, ocr_results
from app.shared.config import settings
from app.shared.context import Principal
from app.shared.db import is_postgres
from app.shared.pagination import PageParams

MAX_PAGE_HITS = 1000
SNIPPET_RADIUS = 80


@dataclass
class PageHit:
    page_number: int
    snippet: str
    match_start: int
    match_end: int


@dataclass
class DocumentHit:
    document_id: uuid.UUID
    title: str
    category_id: int
    pages: list[PageHit] = field(default_factory=list)
    title_match: bool = False
    code_match: bool = False  # BUG-55: khớp số, ký hiệu
    phrase: bool = False  # BUG-54: có cụm khớp nguyên văn (xếp trước)
    validity_status: str = "unspecified"  # FR-19 (v0.14): đã tính hết hạn
    valid_until: date | None = None
    expires_in_days: int | None = None  # v1.2.0


def _contains_all(folded: str, terms: list[str]) -> bool:
    return all(t in folded for t in terms)


def _snippet(page_number: int, text: str, nq: str, terms: list[str] | None = None) -> tuple[PageHit, bool]:
    """(đoạn trích, có cụm nguyên văn). Không có cụm nguyên văn thì đánh dấu từ đầu tiên tìm thấy."""
    text = nfc(text)
    folded = fold(text)
    idx, size, phrase = folded.find(nq), len(nq), True
    if idx < 0:
        phrase = False
        found = [(folded.find(t), t) for t in (terms or []) if folded.find(t) >= 0]
        if found:
            idx, word = min(found)
            size = len(word)
    if idx < 0:  # khớp theo từ (tsvector) nhưng khác khoảng trắng/dấu câu
        return PageHit(page_number, text[: SNIPPET_RADIUS * 2].replace("\n", " "), 0, 0), phrase
    start = max(0, idx - SNIPPET_RADIUS)
    end = min(len(text), idx + size + SNIPPET_RADIUS)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    body = text[start:end].replace("\n", " ").replace("\r", " ")
    ms = len(prefix) + (idx - start)
    return PageHit(page_number, f"{prefix}{body}{suffix}", ms, ms + size), phrase


def search(
    db: Session,
    principal: Principal,
    q: str,
    params: PageParams,
    *,
    category_id: int | None = None,
    status: str | None = None,
    include_expired: bool = True,
    validity: str | None = None,
) -> tuple[list[DocumentHit], int]:
    """FR-19: include_expired=False ẩn tài liệu hết hiệu lực (v0.21.3: mặc định hiện, khớp số liệu Tổng quan)."""
    nq = normalize_query(q)
    if not nq:
        return [], 0
    terms = list(dict.fromkeys(nq.split()))
    # BUG-54: mọi từ đều có trong trang (không cần đúng thứ tự); xếp hạng cụm nguyên văn ở bước sau
    match = (
        ocr_results.c.search_vector.op("@@")(func.plainto_tsquery("simple", nq))
        if is_postgres(db)
        else and_(*(ocr_results.c.search_vector.contains(t, autoescape=True) for t in terms))
    )
    now = today()
    allowed = visible_document_ids(
        principal, category_id=category_id, today=now, include_expired=include_expired, validity=validity
    )
    if status:
        latest = latest_status_subquery()
        allowed = allowed.where(
            allowed.selected_columns[0].in_(select(latest.c.document_id).where(latest.c.status == status))
        )
    rows = db.execute(
        select(ocr_results.c.raw_text, document_pages.c.id, document_pages.c.document_id, document_pages.c.page_number)
        .join(document_pages, ocr_results.c.page_id == document_pages.c.id)
        .where(ocr_results.c.search_vector.is_not(None), match, document_pages.c.document_id.in_(allowed))
        .order_by(document_pages.c.document_id, document_pages.c.page_number)
        .limit(MAX_PAGE_HITS)
    ).all()

    # text hiệu lực: bản chỉnh sửa mới nhất của các trang khớp (một truy vấn)
    page_ids = [r[1] for r in rows]
    corrected: dict[uuid.UUID, str] = {}
    if page_ids:
        newest = (
            select(ocr_corrections.c.page_id, func.max(ocr_corrections.c.version).label("v"))
            .where(ocr_corrections.c.page_id.in_(page_ids))
            .group_by(ocr_corrections.c.page_id)
            .subquery()
        )
        for pid, text in db.execute(
            select(ocr_corrections.c.page_id, ocr_corrections.c.corrected_text).join(
                newest, (newest.c.page_id == ocr_corrections.c.page_id) & (newest.c.v == ocr_corrections.c.version)
            )
        ).all():
            corrected[pid] = text

    title_ids: set[uuid.UUID] = set()
    code_ids: set[uuid.UUID] = set()
    phrase_ids: set[uuid.UUID] = set()
    for doc_id, title, code in document_search_keys(db, allowed):
        ft, fc = fold(nfc(title or "")), normalize_query(code or "")
        if _contains_all(ft, terms):
            title_ids.add(doc_id)
            if nq in ft:
                phrase_ids.add(doc_id)
        if fc and _contains_all(fc, terms):
            code_ids.add(doc_id)
            if nq in fc:
                phrase_ids.add(doc_id)
    briefs = document_brief(db, {r[2] for r in rows} | title_ids | code_ids)
    groups: dict[uuid.UUID, DocumentHit] = {}
    for raw_text, page_id, doc_id, page_number in rows:
        hit = groups.get(doc_id)
        if hit is None:
            b = briefs.get(doc_id, {})
            hit = DocumentHit(doc_id, b.get("title", ""), b.get("category_id", 0))
            groups[doc_id] = hit
        page_hit, phrase = _snippet(page_number, corrected.get(page_id, raw_text), nq, terms)
        hit.pages.append(page_hit)
        hit.phrase = hit.phrase or phrase
    for doc_id in title_ids | code_ids:
        if doc_id not in groups:
            b = briefs.get(doc_id, {})
            groups[doc_id] = DocumentHit(doc_id, b.get("title", ""), b.get("category_id", 0))
        hit = groups[doc_id]
        hit.title_match = doc_id in title_ids
        hit.code_match = doc_id in code_ids
        hit.phrase = hit.phrase or doc_id in phrase_ids

    def rank(h: DocumentHit) -> tuple[int, int, str]:
        both = (h.title_match or h.code_match) and bool(h.pages)
        return (1 if h.phrase else 0, 1 if both else 0, briefs.get(h.document_id, {}).get("created_at") or "")

    for h in groups.values():
        b = briefs.get(h.document_id, {})
        if b:
            h.validity_status = effective_status(b["validity_status"], b["valid_until"], now).value
            h.valid_until = b["valid_until"]
            h.expires_in_days = expires_in_days(
                b["validity_status"], b["valid_until"], now, settings.VALIDITY_REMIND_DAYS
            )
    ordered = sorted(groups.values(), key=rank, reverse=True)
    return ordered[params.offset : params.offset + params.page_size], len(ordered)
