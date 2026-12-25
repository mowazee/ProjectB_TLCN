# Hệ thống số hóa hồ sơ tài liệu doanh nghiệp (ProjectB — SDD v1.0.0)

Tiểu luận chuyên ngành — UTE, Nhóm 3. Mọi yêu cầu, tên dữ liệu và hợp đồng API bám theo
**SDD v1.0.0** (`document/0 -Dac_ta_SDD_v1.0.0.docx`, bản phát hành chính thức). Kỳ này thực hiện **MVP + toàn bộ P2 (P2-01…P2-09)**; P3 (RAG) để học kỳ sau.

**Trạng thái (26/12/2026):** MVP + P2 + phân hệ quản trị/tài khoản + bổ sung sau demo (SDD v0.13–v1.0.0: FR-14…FR-21,
D-12…D-24) đã hiện thực; đặc tả v1.0.0 (bản phát hành chính thức) khớp với code; CI xanh trên mọi PR (#1–#87); đang chạy production trên VPS
VNPT từ 26/12 (trước đó Google Cloud; HTTPS, triển khai tự động bằng tag `vX.Y.Z`, bản hiện tại v1.0.1 — [docs/DEPLOY.md](docs/DEPLOY.md)); SonarCloud 0 issue mở; quét bảo mật (gitleaks, Trivy) đạt; đã kiểm thử hộp đen 99 test case (môn Kiểm thử phần mềm) và đo lại số liệu trên bản build production (20/12). Việc còn lại chủ yếu cần **dữ liệu thật** để đo chất lượng OCR,
trích xuất, phân loại — xem [SUMMARY.md](SUMMARY.md) mục 4.

ProjectB được dựng mới hoàn toàn từ baseline v0.5 (React SPA + FastAPI API-only, modular monolith có điểm mở rộng).
ProjectA (`D:\ProjectA_TLCN`) giữ lại làm tham chiếu bản MVP cũ (Jinja2).

| Phiên bản đặc tả | Ngày | Nội dung chính |
|---|---|---|
| v0.6 | 16/10/2026 | Hợp thức hóa 10 chênh lệch giữa v0.5 và code |
| v0.7 | 18/10/2026 | Phân hệ quản trị và tài khoản (FR-09…FR-12), vai trò Người dùng thông thường |
| v0.8 | 18/10/2026 | Chia sẻ tài liệu đã xuất bản (FR-13, D-09) |
| v0.9 | 21/10/2026 | Chọn danh mục tự động khi tải lên (D-10); OCR vùng ảnh trong trang PDF có lớp chữ |
| v0.10 | 21/10/2026 | Dừng OCR, xử lý văn bản ký số, model OCR nhanh |
| v0.11 | 21/10/2026 | OCR chữ in tiếng Việt bằng VietOCR, chống nghiêng, lọc ký tự lạ (GUIDE mục 9) |
| v0.12 | 26/10/2026 | D-11 quyền sửa theo chủ sở hữu và trạng thái duyệt (Rút lại / Trả lại); nhập hàng loạt có Danh mục gợi ý |
| v0.13 | 10/11/2026 | Bổ sung sau demo: cấu hình thời gian lưu trữ (FR-14), tài liệu đi kèm (FR-15), gộp nhiều file (FR-16), thống kê (FR-17), chia sẻ ra ngoài bằng link + OTP (FR-18), bản cứng/Kho chung (D-12), tìm theo tên, OCR Editor |
| v0.14 | 11/11/2026 | Hiệu lực tài liệu (FR-19, D-14), duyệt/xuất bản/từ chối hàng loạt (FR-20), lịch sử thay đổi tài liệu không bị dọn theo thời hạn audit (D-15) |
| v0.15 | 11/11/2026 | Đồng bộ bản hiện thực: hàng đợi lưu 30 ngày, xóa vĩnh viễn không giữ nhật ký, nhập hàng loạt chỉ theo manifest.csv (D-16), trang Hướng dẫn sử dụng (FR-21) |
| v0.16 | 28/11/2026 | Đồng bộ bản hiện thực PR #45–#60: Admin tải lên tài liệu Hướng dẫn sử dụng (FR-21, bảng guide_documents), yêu cầu mượn của tài liệu bị xóa tự bị từ chối (P2-07, D-17), lọc nhật ký theo tên, CI bảo mật và SonarCloud, số đo kiểm thử tải NFR-04 |
| v0.21 | 08/12/2026 | Đồng bộ bản hiện thực PR #62–#72 (release v0.17.0…v0.21.2; số phiên bản đặc tả theo số phát hành): khóa tài khoản sau 5 lần sai, quên mật khẩu qua email (D-18); xác nhận mượn khi xóa, chặn xóa tài liệu đã xuất bản, thùng rác Xóa ngay / Dọn sạch / nhật ký đã xóa vĩnh viễn (D-19); chỉ job OCR, trích xuất, phân loại được Chạy lại/Dừng, lô nhập không giữ file tạm (D-20); cấu hình email trên giao diện; Tổng quan lọc thời gian; tự xoay trang scan; CD lên VPS, HTTPS |
| v0.25 | 19/12/2026 | Đồng bộ bản hiện thực PR #74–#79 (release v0.21.3…v0.25.0): form Duyệt có danh mục và mục kiểm tra (UC-44), lý do từ chối duyệt/mượn, lịch sử phiếu mượn, tab Chờ xuất bản; cảnh báo tài liệu trùng (D-21); thông báo của tài liệu đã xóa tự xóa, thông báo đã đọc tự dọn sau 90 ngày (D-22, UC-43); ngày dd/mm/yyyy, giờ email theo giờ Việt Nam; phiên bản hệ thống ở màn hình đăng nhập và thanh bên; migration 0122–0124 |
| v1.0.0 | 26/12/2026 | **Bản phát hành chính thức.** Đồng bộ bản hiện thực PR #80–#85 (release v0.25.1, v0.25.2, v1.0.0) sau hai đợt kiểm thử hộp đen: không thêm chức năng; mượn hồ sơ tối đa 90 ngày, kiểm lại bản cứng khi duyệt, không đổi kho khi đang mượn, vị trí kho từng lượt (D-23); Rút lại mới sửa, xuất bản lại sau khi sửa phải kiểm tra lại (D-24); tìm theo từ, so khớp không phân biệt dấu; file 3 thêm mục II.K, luồng 10, Hình 8e; migration 0125 |

## Kiến trúc

```
Trình duyệt ── React SPA (Vite, TS) ──/api──► Nginx ──► FastAPI (API-only, modular layered monolith)
                                                          │  PostgreSQL (metadata, OCR, audit, FTS)
                                                          │  Redis (session TTL + hàng đợi)
                                                          ▼
                                    Celery worker (OCR in + chữ viết tay, hàng đợi default,ocr,ocr_hw) / beat
                                                          │
                                                   Private storage (file gốc, ảnh trang)
```

- **Backend** `backend/app/modules/<module>/{presentation,application,domain,infrastructure}` + `module.py` (ModuleSpec).
  Quy tắc phụ thuộc R1–R10 kiểm tự động bằng **import-linter** (5 contract).
- **6 điểm mở rộng**: module registry (`app/registry.py`), job kind registry (task chung `jobs.run`), domain event
  (phát sau commit), port (OcrEngine, StoragePort, Notifier), API truy vấn công khai, UI registry (`frontend/src/app/registry.ts`).
- **Cờ tính năng** `FEATURES_ENABLED`: router P2 chỉ gắn khi bật (tắt → 404); `/api/auth/me` trả `features` để React ẩn/hiện màn hình.
- **OCR:** chữ in đọc bằng VietOCR (PaddleOCR dò dòng), chữ viết tay bằng VietOCR trên hàng đợi `ocr_hw`; một worker
  xử lý cả hai (GUIDE mục 4.3, 9).
- **Quyền sửa (D-11):** theo người tải lên và trạng thái duyệt; API trả `permissions` để giao diện ẩn/mờ nút (GUIDE mục 3).
- **Giao diện:** design token + component dùng chung, icon `lucide-react`, nền **sáng/tối** (nút trên thanh tiêu đề:
  theo hệ thống → sáng → tối, lưu lựa chọn). Quy ước khi sửa giao diện: GUIDE mục 4.2.
- **Bổ sung v0.13:** tài liệu đi kèm + tải cả bộ, gộp nhiều file khi tải lên, nhập hàng loạt theo bộ hồ sơ, OCR
  Editor mức 1, Thống kê và Cấu hình thời gian lưu trữ (Admin), bản cứng/Kho chung khi gửi duyệt, chia sẻ ra ngoài bằng
  link + OTP email (cần SMTP — GUIDE mục 4.4). Hướng dẫn dùng: GUIDE mục 3 (Chức năng bổ sung v0.13).
- **Bổ sung v0.14–v0.15:** hiệu lực tài liệu (khai báo khi gửi duyệt, tự hết hạn, nhắc trước 7 ngày, ẩn mặc định),
  duyệt/xuất bản/từ chối hàng loạt tối đa 20 tài liệu, nhập hàng loạt chỉ theo `manifest.csv`, hàng đợi lưu 30 ngày,
  tài liệu quá hạn thùng rác bị xóa vĩnh viễn cùng nhật ký, trang Hướng dẫn sử dụng. GUIDE mục 3 (Chức năng v0.14–v0.16).
- **Bổ sung v0.17–v0.21:** khóa tài khoản sau 5 lần sai mật khẩu và quên mật khẩu qua email; Admin cấu hình email
  (SMTP) ngay trên giao diện; xóa tài liệu đang có mượn phải xác nhận, tài liệu đã xuất bản không xóa được; thùng rác
  có nhật ký đã xóa vĩnh viễn, Admin Xóa ngay / Dọn sạch; Tổng quan lọc theo thời gian; cấu hình số ngày lưu hàng đợi
  và nhật ký thùng rác; OCR tự xoay thẳng trang scan, nguồn dự phòng model VietOCR. GUIDE mục 3 (Chức năng v0.17–v0.21).
- **Bổ sung v0.22–v0.25 (sau hai vòng dùng thử production):** form Duyệt có danh mục và mục kiểm tra, lý do từ
  chối duyệt/mượn, lịch sử phiếu mượn, tab Chờ xuất bản; cảnh báo tài liệu trùng; cảnh báo khi xác nhận trường
  trích xuất; trang "không có quyền truy cập"; ngày dd/mm/yyyy, giờ email theo giờ Việt Nam; thông báo của tài
  liệu đã xóa tự xóa, thông báo đã đọc tự dọn sau 90 ngày; phiên bản hệ thống ở màn hình đăng nhập và thanh bên.
  GUIDE mục 3.
- **Chất lượng và bảo mật:** CI chặn merge khi lint/test đỏ, có secret (gitleaks), lỗ hổng HIGH/CRITICAL (Trivy,
  pip-audit, npm audit); SonarCloud Automatic Analysis gắn Quality Gate cho mỗi PR; cài thư viện chỉ từ wheel và không
  chạy script cài đặt npm; container web chạy Nginx không quyền root. Quy ước: [CONTRIBUTING.md](CONTRIBUTING.md).
- **Sao lưu (NFR-03):** service `backup` sao lưu hằng ngày database + file, mỗi bản tự thử khôi phục (GUIDE mục 6.4).

| Module lõi (MVP) | P2 (cờ) |
|---|---|
| auth, users, categories, documents, jobs, ocr, search, dashboard, audit; v0.13: settings, analytics, sharing; v0.16: guides | workflow (P2-01), highlight (P2-02), handwriting (P2-03), extraction (P2-04), classification (P2-05), versions (P2-06), borrowing + notifications (P2-07), imports (P2-08), rollback (P2-09) |

## Cấu trúc thư mục

```
backend/            FastAPI + Celery (app/, alembic/ 0001…0126, tests/, eval/, scripts/)
frontend/           React + TypeScript + Vite (src/app, src/features/* - 19 feature, src/shared)
infra/nginx/        default.conf (SPA + reverse proxy /api, CSP)
infra/backup/       backup.sh (sao lưu/khôi phục, chạy trong service backup/restore)
docs/openapi.json   hợp đồng API (sinh types React: npm run gen:api)
document/           đặc tả v1.0.0 (bản phát hành chính thức): SDD, Đặc tả đề tài, Use Case/Sequence/ERD (+ khảo sát); script CSDL v1.0.0 (24 bảng, sinh từ Alembic)
tests/e2e/          Playwright (Python) chạy trên hệ thống thật
.github/workflows/  backend.yml, frontend.yml, e2e.yml (ma trận cờ P2), compose.yml (Docker + sao lưu),
                    security.yml (gitleaks, Trivy), release.yml (image phiên bản lên GHCR), deploy.yml (SSH lên VPS,
                    tự quay về bản trước nếu lỗi, dọn image phiên bản cũ); SonarCloud Automatic Analysis
compose.yaml        Docker Compose (profile rag, tools — tools có Mailpit thử email); compose.dev.yaml
scripts/            demo_start/stop.ps1 (demo một chạm), docker_start/stop.ps1, deploy.sh (chạy trên server)
```

## Chạy nhanh

- **Demo trên Windows (không cần Docker/Redis):** bấm đúp `demo-start.cmd` → mở http://127.0.0.1:8080.
  Trong PowerShell phải gõ `.\demo-start.cmd` (có `.\`). Dừng: `.\demo-stop.cmd`. Đang chạy Docker ở cổng 8080 thì
  dùng `.\demo-start.cmd -Port 8081`. Chi tiết: [GUIDE.md](GUIDE.md) mục 3.
- **Docker (giống production — Redis session/broker, worker + beat trong container):** cài Docker Desktop
  (GUIDE mục 6.1, nên cấp ≥ 6 GB RAM) rồi `.\docker-start.cmd -Demo` → http://127.0.0.1:8080. Sau khi sửa code:
  `.\docker-start.cmd -Build`. Dừng: `.\docker-stop.cmd`.

Tài khoản demo: `admin / Admin@12345` (bản Docker: mật khẩu admin là `DEMO_ADMIN_PASSWORD` trong `.env`), `nhanvien`,
`kiemduyet`, `ketoan`, `nguoidung` (Người dùng thông thường: chỉ xem tài liệu đã xuất bản) / `Demo@12345`.

## Kiểm thử

| Bộ | Lệnh | Kết quả hiện tại (26/12/2026) |
|---|---|---|
| Backend (SQLite) | `cd backend; .\.venv\Scripts\python.exe -m pytest -q` | 616 passed, 4 skipped |
| Backend, mọi cờ P2 bật (NFR-09) | `$env:TEST_FEATURES="all"; ... pytest -q` | xanh (CI) |
| Backend trên PostgreSQL 18 + Redis | CI `backend.yml` (6 tổ hợp cờ) | xanh mỗi PR |
| Frontend | `cd frontend; npm test` (độ phủ: `npm run test:coverage`) | 160 passed (38 file) |
| Độ phủ dòng lệnh | artifact `backend-coverage`, `frontend-coverage` của CI | backend 93%, frontend 76% |
| Lint/kiểu/ranh giới | ruff, mypy, lint-imports (5 contract), eslint, tsc, prettier | sạch |
| Bảo mật, phân tích tĩnh | gitleaks, Trivy, pip-audit, `npm audit`, bandit; SonarCloud (Quality Gate mỗi PR) | 0 secret, 0 lỗ hổng HIGH/CRITICAL; SonarCloud Quality Gate đạt, 0 issue mở |
| Kiểm thử tải NFR-04 | `tests/load/load_test.py` (docs/TEST_PLAN.md mục 8) | đạt: 20 người p95 476 ms, 50 người p95 1 400 ms, lỗi 0% (bản build production trên Docker, 20/12) |
| E2E | `pytest tests/e2e --browser chromium` (demo đang chạy) | xanh trên CI (ma trận mvp, p2-dot-1, p2-tat-ca); chạy trên bản build production (Docker) đã có dữ liệu 21/12: 13 passed, 1 skipped |
| Docker + sao lưu/khôi phục | CI `compose.yml` | xanh |
| Độ chính xác OCR (NFR-08) | `backend/eval/ocr_eval.py` | 98,8% ký tự trên 27 trang (scan thật 98,2%), WER 3,95% (bản build production, 20/12) |
| Kiểm thử hộp đen (môn Kiểm thử phần mềm) | 99 test case thủ công, lỗi quản lý trên Jira | 88/99 đạt lần chạy đầu; 12 lỗi: cả 12 đã sửa và kiểm thử lại đạt (2 lỗi mở lại 1 lần, sửa xong 21/12); kiểm thử hộp đen đợt 2 (file TC_FAIL, TC_FAIL2): 68 lỗi (44 + 24), cả 68 đã sửa ở PR #84 (v1.0.0), chờ kiểm thử lại |

Lỗi phát hiện được theo dõi ở **GitHub Issues** (nhãn `bug`, mẫu báo lỗi `.github/ISSUE_TEMPLATE/bug_report.yml`).

Quy ước đóng góp, chất lượng và kiểm soát mã do AI hỗ trợ: [CONTRIBUTING.md](CONTRIBUTING.md); nợ kỹ thuật:
[docs/TECH_DEBT.md](docs/TECH_DEBT.md).

## Hồ sơ minh chứng theo rubric

| Minh chứng | Tài liệu |
|---|---|
| Đặc tả yêu cầu, thiết kế (SRS/SDD), sơ đồ UC/Sequence/ERD | `document/` (SDD, Đặc tả đề tài, Use Case/Sequence/ERD v0.25, script CSDL) |
| Sơ đồ ngữ cảnh, sơ đồ thành phần | [docs/design/](docs/design/) (`context.png`, `components.png`, nguồn `.dot`) |
| Từ điển dữ liệu, quy tắc nghiệp vụ | [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md), [docs/BUSINESS_RULES.md](docs/BUSINESS_RULES.md) |
| Kế hoạch kiểm thử, kiểm thử tải, quản lý lỗi | [docs/TEST_PLAN.md](docs/TEST_PLAN.md), [tests/load/](tests/load/), GitHub Issues, Jira (dự án TLCN – môn Kiểm thử phần mềm) |
| Coding convention, kiểm soát mã AI, nợ kỹ thuật | [CONTRIBUTING.md](CONTRIBUTING.md), [docs/TECH_DEBT.md](docs/TECH_DEBT.md) |
| Nhật ký sử dụng AI | [docs/AI_USAGE_LOG.md](docs/AI_USAGE_LOG.md) |
| Thực nghiệm người dùng (kịch bản, phiếu SUS, script tổng hợp) | [docs/user-testing/](docs/user-testing/) |
| Triển khai production, CI/CD | [docs/DEPLOY.md](docs/DEPLOY.md), `.github/workflows/deploy.yml` |
| Hướng dẫn sử dụng cho người dùng cuối | `document/6 - Huong_dan_su_dung_he_thong.docx` (tải lên trang Hướng dẫn sử dụng) |

Tài liệu khác: [GUIDE.md](GUIDE.md) (cài đặt, sử dụng, vận hành, Git/CI, sự cố, OCR) · [SUMMARY.md](SUMMARY.md)
(trạng thái, truy vết, chênh lệch so với đặc tả, việc còn lại) · [backend/eval/README.md](backend/eval/README.md) (đánh giá NFR-08).
