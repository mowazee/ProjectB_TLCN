"""BR-25 (v0.21.2): chỉ job OCR, trích xuất, phân loại được Chạy lại/Dừng; nhập hàng loạt chỉ giữ file nhập thành
công, vùng tạm của lô bị xóa khi lô kết thúc (kể cả lỗi) và tác vụ định kỳ dọn phần còn sót.

Sự cố tái hiện: job nhập hàng loạt lỗi vẫn có nút Chạy lại; bấm thì hệ thống nhập lại cả lô từ file tạm còn nằm
trên server dù người dùng không tải lại.
"""

import io
import os
import time
import uuid
import zipfile
from pathlib import Path
from uuid import UUID

import pytest

from app.modules.imports.application import batch
from app.modules.jobs.application.create import create_job
from app.modules.jobs.application.queries import ensure_controllable
from app.modules.jobs.application.runner import run_job
from app.modules.jobs.infrastructure.models import ProcessingJob
from app.shared.config import settings
from app.shared.errors import ConflictError
from tests.conftest import make_pdf

F = "imports"


def _zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _staging() -> Path:
    return Path(settings.STORAGE_ROOT) / batch.PREFIX


def _documents_on_disk() -> set[str]:
    root = Path(settings.STORAGE_ROOT) / "documents"
    return {p.name for p in root.iterdir()} if root.is_dir() else set()


def _start(c, seed, files) -> UUID:
    r = c.post("/api/imports", data={"category_id": str(seed["category"].id)}, files=files)
    assert r.status_code == 202, r.text
    return UUID(r.json()["job_id"])


@pytest.mark.parametrize("kind", ["OCR", "EXTRACT", "CLASSIFY"])
def test_document_processing_jobs_stay_controllable(kind):
    ensure_controllable(ProcessingJob(kind=kind))


@pytest.mark.parametrize("kind", ["BULK_IMPORT", "EMAIL"])
def test_other_jobs_cannot_be_retried_or_cancelled(kind):
    with pytest.raises(ConflictError) as e:
        ensure_controllable(ProcessingJob(kind=kind))
    assert e.value.code == "JOB_NOT_CONTROLLABLE"


def test_failed_bulk_import_cannot_be_rerun_and_leaves_no_files(seed, login, db, enqueued):
    c = login("officer", features=F)
    job_id = _start(c, seed, [("files", ("lo.zip", _zip({"a.pdf": make_pdf(["A"])}), "application/zip"))])
    assert c.post(f"/api/jobs/{job_id}/cancel").json()["error"]["code"] == "JOB_NOT_CONTROLLABLE"  # đang chờ
    before = _documents_on_disk()
    assert run_job(job_id).value == "failed"  # ZIP không có manifest.csv: cả lô lỗi
    db.rollback()
    payload = db.get(ProcessingJob, job_id).payload
    assert not (_staging() / payload["batch"]).exists()  # không còn file tạm để "nhập lại"
    r = c.post(f"/api/jobs/{job_id}/retry")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "JOB_NOT_CONTROLLABLE"
    assert _documents_on_disk() == before


def test_only_successful_files_are_stored(seed, login, db, enqueued):
    c = login("officer", features=F)
    archive = _zip(
        {
            "manifest.csv": b"file_name,title\nok.pdf,Hop le\nhong.pdf,File hong\nthieu.pdf,Khong co file\n",
            "ok.pdf": make_pdf(["Hop le"]),
            "hong.pdf": b"%PDF-1.4 day khong phai pdf",
        }
    )
    before = _documents_on_disk()
    job_id = _start(c, seed, [("files", ("lo.zip", archive, "application/zip"))])
    assert run_job(job_id).value == "completed"
    rep = c.get(f"/api/imports/{job_id}").json()
    assert rep["imported"] == 1
    assert rep["errors"] == 2  # file lỗi chỉ có trạng thái trong báo cáo
    imported = [f["document_id"] for f in rep["files"] if f["status"] == "imported"]
    assert _documents_on_disk() - before == set(imported)
    db.rollback()
    assert not (_staging() / db.get(ProcessingJob, job_id).payload["batch"]).exists()


def _folder(name: str, age_seconds: float) -> Path:
    path = _staging() / name
    path.mkdir(parents=True, exist_ok=True)
    (path / "0000").write_bytes(b"x")
    stamp = time.time() - age_seconds
    os.utime(path, (stamp, stamp))
    return path


def test_cleanup_staging_keeps_running_batches_and_new_uploads(db, enqueued):
    hour = batch.STAGING_GRACE_SECONDS
    running, failed = uuid.uuid4().hex, uuid.uuid4().hex
    for name, status in ((running, "queued"), (failed, "failed")):
        job = create_job(db, kind=batch.KIND, document_id=None, queue="default", payload={"batch": name})
        job.status = status
    db.commit()
    keep_running = _folder(running, 5 * hour)
    drop_failed = _folder(failed, 5 * hour)
    drop_orphan = _folder(uuid.uuid4().hex, 2 * hour)  # job đã bị dọn khỏi hàng đợi / không có job
    keep_new = _folder(uuid.uuid4().hex, 60)  # request tải lên có thể chưa commit job

    assert batch.cleanup_staging() == 2
    assert keep_running.exists()
    assert keep_new.exists()
    assert not drop_failed.exists()
    assert not drop_orphan.exists()


def test_cleanup_staging_without_folder_is_noop(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_ROOT", str(tmp_path))
    assert batch.cleanup_staging() == 0
