"""Rà tài liệu bị mất file trong storage (chỉ đọc, không sửa gì).

Bối cảnh (v0.21.1): trước bản này, xóa vĩnh viễn tài liệu xóa FILE trước rồi mới xóa bản ghi; trên production bước CSDL
luôn lỗi (trigger append-only của audit_logs) nên tài liệu còn trong thùng rác nhưng file đã mất.
Script liệt kê tài liệu (đang dùng hoặc trong thùng rác) thiếu file gốc hoặc ảnh trang để quyết định xử lý.

    docker compose exec api python scripts/check_storage.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app import registry
from app.modules.documents.infrastructure.models import Document, DocumentPage
from app.shared.db import SessionLocal
from app.shared.storage import get_storage


def main() -> int:
    registry.activate()
    storage = get_storage()
    problems = 0
    with SessionLocal() as db:
        docs = db.scalars(select(Document).order_by(Document.lifecycle_status, Document.created_at)).all()
        for doc in docs:
            original = storage.exists(doc.storage_key)
            pages = db.scalars(select(DocumentPage).where(DocumentPage.document_id == doc.id)).all()
            missing_pages = [p.page_number for p in pages if p.image_key and not storage.exists(p.image_key)]
            if original and not missing_pages:
                continue
            problems += 1
            state = "THÙNG RÁC" if str(doc.lifecycle_status) == "deleted" else "đang dùng"
            print(
                f"[{state}] {doc.title} (id {doc.id}): "
                f"{'thiếu file gốc' if not original else 'file gốc OK'}"
                f"{f'; thiếu ảnh trang {missing_pages}' if missing_pages else ''}"
            )
        print(f"Đã rà {len(docs)} tài liệu: {problems} tài liệu thiếu file.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
