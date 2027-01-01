# Tóm tắt trạng thái ProjectB (baseline SDD v1.0.0 – bản phát hành chính thức) — cập nhật 26/12/2026

Trạng thái chung: **MVP + toàn bộ P2 (P2-01…P2-09) + phân hệ quản trị/tài khoản (FR-09…FR-13) + các bổ sung sau
demo 09/11 (SDD v0.13–v1.0.0: FR-14…FR-21, D-12…D-24) đã hiện thực**; đặc tả v1.0.0 (bản phát hành chính thức) khớp với code; CI xanh trên mọi
PR (#1–#87); chạy production từ 04/12 trên VPS Google Cloud, từ 26/12 chuyển sang VPS VNPT (HTTPS, CD bằng tag, bản hiện tại v1.0.1, 17 lần phát hành); từ 28/11 bổ sung hồ sơ minh chứng theo rubric chấm đồ án (quét bảo mật, SonarCloud 0 issue, độ phủ, kế hoạch
kiểm thử, tài liệu thiết kế, AI Usage Log, bộ thực nghiệm người dùng). Việc còn lại chủ yếu cần **dữ liệu thật** để đo chất lượng và thử gửi email thật qua Gmail (mục 4).

## 1. Đã hoàn thành

| Hạng mục | Nội dung | Bằng chứng |
|---|---|---|
| Backend MVP | 9 module lõi (auth, users, categories, documents, jobs, ocr, search, dashboard, audit), 4 lớp mỗi module; v0.13 thêm 3 module lõi settings, analytics, sharing; v0.16 thêm module lõi guides; v0.17–v0.21: khóa tài khoản, quên mật khẩu (auth), cấu hình email (settings), thùng rác Xóa ngay/Dọn sạch/nhật ký (documents/purge) | test API/unit trong `backend/tests/` |
| Backend P2 | P2-01…P2-09 (10 module/file bổ sung), cờ `FEATURES_ENABLED`, router tắt → 404 | test_p2_*.py |
| Quản trị và tài khoản | FR-09 tài khoản của tôi, FR-10 phòng ban, FR-11 hàng đợi xử lý, FR-12 vai trò Người dùng thông thường + nhóm quyền, FR-13 chia sẻ | test_v07_*.py, test_v08_sharing.py |
| Quyền sửa (D-11) | Policy ở `documents/domain/policies.py`, `DocumentOut.permissions` + `edit_lock_reason`, action `withdraw`/`return` | test_v012_permissions.py (ma trận 288 trường hợp); e2e test_review_locks_editing_d11 |
| Điểm mở rộng | ModuleSpec + registry, job kind registry (`jobs.run`), event sau commit, port OcrEngine/Storage/Notifier/EmailSender (v0.13), hook trước khi gửi duyệt (`shared/submit_hooks`, v0.13), hook trước khi xóa (`shared/delete_hooks`, v0.17), API truy vấn công khai, UI registry + slot | import-linter 5 contract KEPT; ESLint chặn import sai ranh giới |
| CSDL | Alembic `0001_core` + `0101…0106` (mỗi module P2 một revision) + `0107` vai trò Người dùng thông thường, `0108` chia sẻ, `0109` nguồn danh mục, `0110` rút lại/trả lại, `0111…0115` bổ sung v0.13 (bản cứng/Kho chung, cấu hình hệ thống, thống kê theo ngày, tài liệu đi kèm, link chia sẻ ra ngoài), `0116` hiệu lực tài liệu (v0.14), `0117` gỡ yêu cầu mượn bị treo (chỉ dữ liệu), `0118` tài liệu hướng dẫn (v0.16), `0119` khóa tài khoản + `password_reset_tokens` (v0.17), `0120` `trash_entries`, `0121` trigger audit nhận cờ `app.audit_purge` (v0.21), `0122` lý do từ chối mượn (v0.22), `0123` mã băm file + mốc thời gian phiếu mượn (v0.23), `0124` `notifications.document_id` (v0.25), `0125` `borrow_requests.storage_location` (v1.0.0), `0126` dọn thông báo cần duyệt gửi nhầm (v1.0.1, chỉ dữ liệu); trigger audit append-only (cho phép ON DELETE SET NULL) | `alembic check` sạch trên SQLite và PostgreSQL; upgrade/downgrade/upgrade (CI mỗi PR) |
| Đặc tả | `document/` v1.0.0 (bản phát hành chính thức, 26/12; quyết định đến D-24): SDD (file 0), Đặc tả đề tài (file 2), Use Case/Sequence/ERD (file 3: Hình 1, 2, 2b–2f, 3–9, 8b–8e; UC đến UC-44, mục II.K các UC sửa ở v1.0.0; sequence 1–10), script CSDL (file 4, Alembic `0001…0126`, 24 bảng); hướng dẫn sử dụng cho người dùng cuối (file 6); file 1 (khảo sát) không đánh số phiên bản, v0.25 thêm mục VI đối chiếu kết quả thực hiện (cập nhật theo v1.0.0) | script file 4 chạy sạch trên PostgreSQL 18 |
| Frontend | React 19 + TS + Vite 8, React Router 7, TanStack Query 5, CSS Modules, Chart.js; 19 feature (9 lõi + 10 P2, lazy); types sinh từ OpenAPI; v0.13 thêm trang Thống kê, Cấu hình, tab Tài liệu đi kèm, hộp thoại Chia sẻ ra ngoài, trang công khai `/s/:token`; v0.14–v0.15 thêm nhãn/hộp thoại hiệu lực, duyệt hàng loạt, trang Hướng dẫn sử dụng; v0.17–v0.21 thêm trang Quên/Đặt lại mật khẩu, Cấu hình email, bộ lọc thời gian Tổng quan, thùng rác hai phần | 108 test Vitest (29 file); tsc/eslint/prettier sạch |
| Giao diện | Design token + component dùng chung; icon `lucide-react`; sidebar gom nhóm, ô tìm nhanh, avatar; đăng nhập chia đôi; dashboard theo nhóm + biểu đồ; **nền sáng/tối** (theo hệ thống / sáng / tối, lưu lựa chọn); nút theo quyền D-11 | E2E trên giao diện mới; soát ảnh chụp desktop 1440px + mobile 390px, sáng và tối |
| OCR | Chữ in: VietOCR `vgg_seq2seq` (PaddleOCR dò dòng), chia dòng dài, chống nghiêng, lọc ký tự lạ, OCR vùng ảnh trong PDF có lớp chữ, dừng OCR; v0.21 tự xoay thẳng trang scan (PP-LCNet_x1_0_doc_ori), bỏ ký tự NUL, chuẩn hóa điểm NaN, nguồn dự phòng model VietOCR (GitHub Release). Chữ viết tay: VietOCR `vgg_transformer` trên hàng đợi `ocr_hw`, chia dòng, dùng chung model dò dòng | scan thật 87,7% → 98,2% (GUIDE 9.1); test_ocr_vietnamese.py, test_worker_profiles.py |
| Sao lưu (NFR-03) | Service `backup` hằng ngày (database + storage), mỗi bản tự thử khôi phục → OK/WARN/FAILED; `restore` có chốt an toàn | thử thật trên Docker; CI `compose` chạy vòng sao lưu → xóa → khôi phục |
| Hạ tầng | Nginx (SPA + /api, CSP), Dockerfile backend/frontend, compose (một `worker` nghe `default,ocr,ocr_hw` bằng image `docso-backend-hw`, xử lý cả job gửi email `EMAIL`; profile rag, tools — tools có Mailpit thử email), compose.dev, Makefile; CI 7 workflow: backend, frontend, e2e (ma trận cờ P2), compose, security (gitleaks, Trivy), release (image phiên bản lên GHCR, rollback bằng `IMAGE_TAG`), deploy (SSH lên VPS bằng khóa chỉ chạy `scripts/deploy.sh`, sao lưu trước, chờ /health, tự quay về bản trước); Caddy giữ HTTPS, chuyển http sang https, HSTS; SonarCloud Automatic Analysis; web chạy Nginx không quyền root; ruleset `protect-main` | security.yml, release.yml; SonarCloud 0 issue |
| Đánh giá | `backend/eval/`: CER/WER/độ chính xác ký tự, hiệu chỉnh ngưỡng, precision/recall trích xuất, top-1 phân loại, đo chữ viết tay từ bản sửa trong app | chạy với OCR thật trên scan thật (3 trang) và dữ liệu tổng hợp |
| Demo | `demo-start.cmd` / `demo-stop.cmd` (PostgreSQL riêng `.demo\`, worker, beat, API, React :8080 hoặc `-Port`) | đã chạy end-to-end với OCR thật |

### Các đợt hiện thực sau MVP + P2

| Đợt | Nội dung | PR |
|---|---|---|
| SDD v0.7 | Vai trò Người dùng thông thường + nhóm quyền (migration 0107); tài khoản của tôi, thông báo, phòng ban, thu hồi phiên; hàng đợi xử lý, cột/lọc trạng thái duyệt, nút quay lại, menu gom nhóm | #9–#12 |
| SDD v0.8 — FR-13 | Chia sẻ tài liệu đã xuất bản: Riêng tư / Nội bộ (+ phòng ban chọn thêm) / Toàn hệ thống + người đích danh; chỉ mở quyền xem (migration 0108) | #13–#15 |
| SDD v0.9, v0.10 | D-10 Danh mục gợi ý khi tải lên, danh mục hệ thống "Chưa phân loại" (migration 0109); OCR vùng ảnh nhúng trong PDF; văn bản ký số; dừng OCR; model OCR nhanh (scan 17 trang: 1241 s → 67 s) | #16–#19 |
| SDD v0.11 | VietOCR cho chữ in, lọc ký tự lạ, sửa chống nghiêng nhân đôi góc: scan thật 87,7% → 98,2% | #20, #21 |
| P2-08 | Nhập hàng loạt có Danh mục gợi ý; `metadata.csv` thêm `category`, `document_code`, nút Tải file mẫu | #22 |
| SDD v0.12 — D-11 | Quyền sửa theo người tải lên và trạng thái duyệt; Rút lại, Trả lại (migration 0110); giao diện nút theo quyền | #24, #25 |
| P2-03 vận hành | Worker chính nhận cả `ocr_hw` (bỏ `worker-hw` / `-Hw` — trước đây quên `-Hw` thì job chữ viết tay chờ mãi); engine chữ viết tay chia dòng, dùng chung model dò dòng (45–100 → 22–27 s/trang); Nhập hàng loạt có ô Tài liệu viết tay | #26 |
| FR-11 | Hàng đợi xử lý không hiện job của tài liệu trong thùng rác (trước đây hiện và cho Chạy lại → lỗi không tìm thấy tài liệu); khôi phục thì job hiện lại | #27 |
| SDD v0.13 (đặc tả) | Bổ sung sau demo 09/11: FR-14…FR-18, D-12, D-13; UC-30…UC-33; ERD 21 bảng; vẽ lại Hình 1, Hình 8, thêm Hình 2b | #29 |
| FR-06 | Tìm theo nội dung khớp cả tên tài liệu (không dấu), nhãn "Khớp tên tài liệu" | #30 |
| D-12 | Gửi duyệt khai báo bản cứng (kho/kệ hoặc Kho chung), chặn mượn bản nháp và Kho chung, sửa vị trí sau xuất bản (migration 0111) | #31 |
| FR-14 | Admin cấu hình thời gian lưu thùng rác (1–365 ngày) và audit log (180–3650 ngày), beat dọn audit (migration 0112) | #32 |
| FR-05 | OCR Editor mức 1: tô sáng dòng trên ảnh, dòng tin cậy thấp, tìm/thay, hoàn tác, phím tắt, chuyển trang, nháp tự lưu, xem khác biệt | #33 |
| FR-16 | Tải lên nhiều ảnh/PDF gộp thành một PDF, một job OCR | #34 |
| FR-17 | Thống kê hoạt động theo người dùng/phòng ban/thời gian, biểu đồ, xuất CSV; bảng tổng hợp theo ngày (migration 0113) | #35 |
| FR-15 | Tài liệu đi kèm, tải cả bộ (.zip), giữ file gốc khi gộp; nhập hàng loạt theo thư mục/manifest.csv (migration 0114) | #36 |
| FR-18 | Chia sẻ ra ngoài bằng link + OTP email, tối đa 24 giờ, thu hồi; trang công khai `/s/:token`; job `EMAIL` (migration 0115) | #37 |
| SDD v0.14 (đặc tả) | FR-19 hiệu lực tài liệu, FR-20 duyệt hàng loạt, D-14, D-15; UC-34…UC-36; Hình 2c, Hình 9, vẽ lại Hình 8 | #39 |
| D-15 | Dọn audit chỉ xóa log vận hành, giữ lịch sử thay đổi tài liệu | #40 |
| FR-19 | Hiệu lực tài liệu: khai báo khi gửi duyệt, Kiểm duyệt sửa khi duyệt, đổi kèm lý do sau duyệt/xuất bản, hết hạn sau 23:59, nhắc trước 7 ngày, ẩn mặc định (migration 0116) | #41 |
| FR-20 | Duyệt / duyệt và xuất bản / từ chối hàng loạt tối đa 20 tài liệu, checklist, kết quả từng tài liệu; hàng chờ ẩn tài liệu hết hiệu lực (v0.21.3: mặc định hiện) | #42 |
| Vận hành (v0.15) | Hàng đợi lưu 30 ngày; xóa vĩnh viễn không giữ nhật ký; nhập hàng loạt chỉ theo manifest.csv; trang Hướng dẫn sử dụng (FR-21) | #43 |
| SDD v0.15 (đặc tả + P2-08) | Đồng bộ đặc tả với bản hiện thực, D-16, FR-21, UC-37; script CSDL v0.15; README, GUIDE, SUMMARY. Kèm code: `file_name` ghi nhiều file (`;`) để gộp một PDF (tên file và tiêu đề theo `title`, trống thì theo file đầu tiên); nút Tải file mẫu trả ZIP `manifest.csv` + `HUONG-DAN.txt` | #44 |
| Nhật ký, thùng rác | Beat dọn mỗi giờ (tài liệu quá hạn không còn kẹt trong thùng rác sau khi build lại), dọn nhật ký sót; Nhật ký lọc theo tên người dùng/tài liệu, hành động gần đúng; cột Tên tài liệu; Hàng đợi ghi lưu 30 ngày | #45, #46 |
| Chất lượng, bảo mật (rubric TC2.4, TC2.6) | gitleaks, Trivy, pip-audit/npm audit chặn merge; báo cáo độ phủ backend/frontend; image phiên bản GHCR; CONTRIBUTING, nợ kỹ thuật, mẫu PR/báo lỗi; Nginx không quyền root; SonarCloud | #47 |
| Hồ sơ kiểm thử, thiết kế (rubric TC2.1, TC2.3, TC2.5, TC2.7) | Kế hoạch kiểm thử, kiểm thử tải NFR-04, sơ đồ context/component, từ điển dữ liệu, 22 business rules, AI Usage Log, bộ thực nghiệm người dùng (SUS); sửa test E2E chập chờn | #48 |
| SonarCloud | Xử lý 30 issue (cài thư viện chỉ từ wheel, `npm ci --ignore-scripts`, bỏ `npx`, regex không backtracking, log injection, a11y, đổi tên thuộc tính cấu hình) → 0 issue | #57 |
| Hướng dẫn sử dụng + sửa mượn hồ sơ (v0.16) | FR-21: Admin tải lên/sửa/xóa tài liệu hướng dẫn (PDF, Office, ảnh, MP4; kiểm tra nội dung file), mọi người dùng tìm và mở; module `guides`, migration 0118. P2-07: xóa tài liệu thì yêu cầu mượn đang chờ tự bị từ chối và báo người mượn; yêu cầu đang mượn vẫn ghi nhận trả được; migration 0117 sửa dữ liệu yêu cầu bị treo | #59 |
| Kiểm thử tải NFR-04 | Sửa script gửi cookie phiên Secure; đo trên Docker local: 20 người p95 415 ms, 50 người p95 1 183 ms, lỗi 0% | #60 |
| SDD v0.16 (đặc tả) | File 0, 2, 3 lên v0.16 khớp code đến PR #60: FR-21 tải lên, P2-07 tự từ chối, FR-07/FR-08, NFR-02/04/05/06/07, D-17; file 3 thêm UC-38, UC-39, Hình 2d, 8b; script CSDL v0.16 (22 bảng); từ điển dữ liệu, business rules BR-23, BR-24 | #61 |
| Khóa tài khoản, quên mật khẩu, xác nhận mượn khi xóa (v0.17) | Sai mật khẩu 5 lần liên tiếp thì khóa (401 ACCOUNT_LOCKED), quên mật khẩu qua email (link 30 phút, dùng một lần, tối đa 3 thư/giờ), xóa tài liệu đang có mượn phải xác nhận (409 DOCUMENT_HAS_BORROWS, `shared/delete_hooks`); migration 0119; D-18 | #62 |
| CD lên production | VPS Google Cloud (04/12), chuyển sang VPS VNPT (26/12, v1.0.0 qua deploy thủ công, v1.0.1 là lần phát hành tự động đầu tiên trên VPS mới); `deploy.yml` + `scripts/deploy.sh`, docs/DEPLOY.md | #63, #87 |
| OCR trên PostgreSQL | Bỏ ký tự NUL trong lớp chữ PDF và bản sửa OCR (#64); điểm NaN làm hỏng job tài liệu scan nhiều trang (#68) | #64, #68 |
| Cấu hình email (v0.18) | Admin sửa SMTP trên giao diện, mật khẩu mã hóa Fernet (`SETTINGS_SECRET_KEY`), xác nhận bằng mật khẩu Admin, gửi thư thử, quay về `.env` | #65 |
| Tổng quan, hàng đợi, xóa tài liệu (v0.18–v0.19) | Đếm job theo job OCR mới nhất (#66); lọc thời gian, cấu hình lưu hàng đợi 7–365 ngày, ZIP có thư mục bọc ngoài, chặn xóa tài liệu đã xuất bản (409 DOCUMENT_PUBLISHED) (#67) | #66, #67 |
| Thùng rác (v0.20–v0.21) | Admin Xóa ngay, Dọn sạch; nhật ký đã xóa vĩnh viễn (`trash_entries`, migration 0120), tự xóa sau 30 ngày (cấu hình được); job treo không chặn dọn; tự xoay trang scan (#68, #69); trigger audit nhận cờ `app.audit_purge` (0121), xóa CSDL trước rồi mới xóa file, `scripts/check_storage.py` (#70); D-19 | #68–#70 |
| VietOCR dự phòng | Ưu tiên tải model từ vocr.vn, lỗi (chứng chỉ hết hạn) thì lấy bản đính kèm GitHub Release, kiểm SHA-256 (`VIETOCR_MIRROR_URL`) | #71 |
| Hàng đợi, nhập hàng loạt, HTTPS (v0.21.2) | Chỉ job OCR, trích xuất, gợi ý danh mục được Chạy lại/Dừng (409 JOB_NOT_CONTROLLABLE); lô nhập xóa file tạm khi kết thúc, beat dọn vùng tạm sót; hướng dẫn chuyển http sang https; D-20, BR-25 | #72 |
| SDD v0.21 (đặc tả) | File 0, 2, 3 lên v0.21 khớp code đến PR #72: D-18…D-20, UC-40…UC-42, Hình 2e, 8c; script CSDL v0.21 (24 bảng); README, SUMMARY, GUIDE; hướng dẫn sử dụng cho người dùng cuối (file 6) | PR đặc tả v0.21 |
| Kiểm thử production (v0.21.3) | Rút lại chỉ khi Chờ duyệt; tab Chờ xuất bản; hàng đợi ẩn job quá hạn; mặc định hiện tài liệu hết hiệu lực; lọc dòng OCR bịa chữ; cảnh báo trang cần xem lại khi gửi duyệt/duyệt/xuất bản | #74 |
| Dọn thông báo, phiên bản, SonarQube (v0.25) | Beat `purge_read_notifications` xóa thông báo đã đọc tạo quá `notification_retention_days` (mặc định 90, Admin cấu hình 7–365 ở Cấu hình hệ thống; thông báo chưa đọc giữ); "Phiên bản hiện tại" ở màn hình đăng nhập và thanh bên (`__APP_VERSION__`: tag phát hành qua build-arg `APP_VERSION`, cục bộ lấy package.json 0.25.0); tách 300+ `assert a and b` trong test backend thành từng assert (SonarQube python:S9073) | PR v0.25 |
| Thông báo của tài liệu đã xóa (v0.25) | `notifications.document_id` (migration 0124: thông báo cũ lấy từ `link_url` /documents/{id}, xóa thông báo của tài liệu đang trong thùng rác hoặc đã xóa vĩnh viễn); module notifications nghe `DocumentDeleted` để xóa thông báo của tài liệu vừa vào thùng rác; khôi phục không đưa lại; thông báo "yêu cầu mượn bị từ chối vì tài liệu đã bị xóa" không gắn tài liệu nên được giữ | PR v0.25 |
| Giao diện (v0.24, Fix_V3) | Tiêu đề trang "Hệ thống số hóa hồ sơ - tài liệu"; tên hệ thống "Hệ thống số hóa hồ sơ" ở màn hình đăng nhập (chữ lớn hơn), sidebar "Hệ thống số hóa hồ sơ - tài liệu" (2 dòng), thêm tên thành viên nhóm ở màn hình đăng nhập; nút "Dùng cấu hình mặc định"; chữ ở Thùng rác; "Lô gần đây" lấy 5 lô mới nhất từ máy chủ (`GET /api/jobs?kind=BULK_IMPORT`); ô chọn ngày dd/mm/yyyy dùng chung (`DateInput`) thay ô date gốc của trình duyệt | PR v0.24 |
| Kiểm thử production vòng 2 (v0.23, Fix_V2) | Cảnh báo tài liệu trùng (SHA-256 file + tiêu đề, chỉ cảnh báo; báo cáo lô nhập ghi trùng; tác vụ nền tính mã băm file cũ); cảnh báo xác nhận trường trích xuất trống / khác bản tự động; lý do từ chối duyệt dưới Trạng thái duyệt (nhãn `rejected_reason`); lịch sử phiếu mượn (Duyệt/Từ chối bởi, Đã trả xác nhận bởi, kèm giờ - migration 0123, phiếu cũ lấy từ audit); trang chung "Trang không có hoặc không có quyền truy cập" (đường dẫn sai, route theo vai trò, tài liệu 403/404); rút gọn tiêu đề dài ở danh sách; chặn năm ngoài 2000–nay khi lọc ngày; chuẩn hóa khoảng trắng tiêu đề khi tạo/sửa (dữ liệu cũ chuẩn hóa ở 0123); tên tài liệu rút gọn 2 dòng × 50 ký tự (`DocTitle`) ở mọi danh sách/hộp thoại; ngày dd/mm/yyyy, giờ HH:mm dd/mm/yyyy; email ghi giờ theo `APP_TIMEZONE` thay vì UTC | PR v0.23 |
| Góp ý production (v0.22) | Lọc danh sách tài liệu theo tháng/năm/khoảng ngày (mặc định năm nay, Tổng quan truyền khoảng thời gian); lý do từ chối mượn (migration 0122); nhãn "Trả lại – Hủy xuất bản" (`shared/document_marks`); sau xuất bản chỉ KDV/Admin đổi vị trí kho, nút Xác nhận vị trí; form Duyệt có Danh mục + 2 mục kiểm tra; hiệu suất: Hàng chờ duyệt và Danh sách phiếu mượn gom truy vấn (số câu SQL cố định, không tăng theo số dòng) | PR v0.22 |
| Sửa lỗi kiểm thử hộp đen (v0.25.2) | BUG_TK_01: khoảng ngày không hợp lệ thì danh sách tài liệu không gọi máy chủ và không hiện tài liệu nào; BUG_QL_02: form Sửa thông tin báo "Tiêu đề không được để trống", máy chủ trả thông báo kiểm tra dữ liệu (Pydantic) bằng tiếng Việt (`app/shared/http.py`); E2E không phụ thuộc dữ liệu có sẵn | PR #82 |
| Sửa BUG-20 còn trên production (v1.0.1) | Mã chọn người nhận đã đúng từ v1.0.0 nhưng thông báo gửi nhầm tạo trước đó (dữ liệu chuyển sang VPS mới) vẫn còn: migration 0126 xóa thông báo yêu cầu mượn mới / gửi duyệt / rút lại của người không phải Admin và không cùng phòng ban với tài liệu | PR #87 |
| Cải tiến sau kiểm thử thêm (v1.1.0) | Tài liệu Chờ duyệt / Đã duyệt không xóa được kể cả Admin, khôi phục luôn về Nháp kèm dòng Lịch sử duyệt (`restore`, migration 0127), Trả lại được từ Đã duyệt (BR-31); chọn 10/20/50/100 dòng mỗi trang ở mọi danh sách (`Pagination`, `shared/lib/pageSize.ts`); Nhật ký mặc định 30 ngày gần nhất; Tổng quan và Tài liệu mặc định Tất cả khi tải lại / đăng nhập lại (`shared/lib/listReset.ts`), nút Quay lại vẫn giữ bộ lọc; Thống kê có Danh sách tài liệu theo phòng ban, người dùng, thời gian + xuất CSV (`GET /api/documents?owner_id&department_id`, `/api/admin/analytics/documents.csv`), ô Người dùng không còn dừng ở 20 người | PR #88 |
| Cảnh báo sắp hết hiệu lực (v1.2.0) | FR-19: nhắc thêm Kiểm duyệt viên cùng phòng ban (không có thì Admin), nhắc lần hai khi còn 1 ngày (`validity_final_reminded_on`, migration 0128); máy chủ trả `expires_in_days`, nhãn "Sắp hết hiệu lực (còn N ngày)", lọc `validity=expiring`, thẻ đếm ở Tổng quan (`documents_expiring`) | PR #89 |
| Sửa lỗi kiểm thử hộp đen đợt 2 (v1.0.0) | 68 lỗi từ file TC_FAIL (44) và TC_FAIL2 (24). Mượn: duyệt kiểm lại bản cứng (422 NO_PHYSICAL_COPY) và lưu vị trí kho lúc duyệt vào phiếu (migration 0125, lượt cũ dựng lại từ nhật ký), không đổi vị trí khi đang cho mượn (409 DOCUMENT_ON_LOAN) hay bỏ bản cứng khi còn yêu cầu chờ (409 BORROW_PENDING_EXISTS), lý do từ chối ≥ 5 ký tự, mục đích ≤ 500 ký tự. Duyệt: xuất bản lại sau khi sửa nội dung phải xác nhận đủ mục kiểm tra (422 CHECKLIST_REQUIRED). Tìm kiếm theo từ (không cần đúng thứ tự), khớp số/ký hiệu; lọc nhật ký, tra người dùng, hướng dẫn không phân biệt dấu. Tab Tài liệu đi kèm chặn file trùng nội dung (409 ATTACHMENT_DUPLICATE). Giao diện: bộ lọc giữ trên URL, hỏi trước khi đóng hộp thoại đang nhập, chi tiết nhật ký Trước/Sau bằng tiếng Việt, thông báo lỗi lô nhập kèm chi tiết, lý do không có gợi ý danh mục. Pillow 13.0.0 (vá CVE) | PR #84 |
| Triển khai (v0.25.1) | `scripts/deploy.sh` xóa image `docso-*` của các phiên bản khác bản đang chạy và bản mới **trước khi pull** (và sau khi lên được), giữ đúng một bản để quay về — VPS từng hết đĩa khi kéo image v0.25.0 | #80 |
| Bug tracker | GitHub Issues #49–#56 (nhãn `bug`): 8 lỗi đã gặp, đủ vòng đời, kèm PR sửa và test hồi quy | — |

### Kết quả kiểm thử (26/12/2026)

| Bộ | Kết quả |
|---|---|
| Backend pytest (SQLite), cờ tắt / mọi cờ bật | 631 passed, 4 skipped / xanh trên CI (6 tổ hợp cờ) |
| CI `backend`: pytest × 6 tổ hợp cờ P2 trên PostgreSQL 18 + Redis thật, migrations | xanh trên mọi PR (#1–#87) |
| CI `compose`: Docker Compose (Redis + worker + beat + Nginx) → E2E → restart Redis → sao lưu/khôi phục | xanh (chạy khi PR đổi Docker/infra) |
| Frontend Vitest | 172 passed (39 file) |
| E2E Playwright, mọi cờ bật (bản build production trên Docker, đã có dữ liệu, 21/12) | 13 passed, 1 skipped (test màn hình khi tắt cờ). Đã sửa 2 chỗ test phụ thuộc dữ liệu: chữ "n/m file đã nhập" chỉ kiểm sau khi sang trang Báo cáo lô (trước đó khớp cả dòng của lô cũ trong Lô gần đây); tên danh mục tra theo mã `BAO-CAO` thay vì so cứng tên (Admin có thể đổi tên) |
| CI `e2e`: 3 tổ hợp cờ (MVP, P2 đợt 1, tất cả) | xanh trên mọi PR (ở chế độ MVP các test P2 tự bỏ qua) |
| ruff, ruff format, mypy, lint-imports, ESLint, tsc, Prettier | sạch |
| Độ phủ dòng lệnh (đo lại 25/12) | backend 93% (616 passed, 4 skipped), frontend 76% |
| Bảo mật: gitleaks (toàn bộ lịch sử), Trivy, pip-audit, npm audit, bandit | 0 secret; 0 lỗ hổng HIGH/CRITICAL |
| SonarCloud (nhánh `main`, 21/12) | Quality Gate đạt; 0 bug, 0 lỗ hổng, 0 code smell mở; trùng lặp 0%. 11 issue do quy tắc mới bật ngày 18/12 (S8544 ở workflow/Dockerfile, S8786, S9379) đã xem xét và đánh dấu Accepted kèm giải thích (CONTRIBUTING mục Chất lượng) |
| Tỉ lệ lượt chạy CI xanh | 94,4% (586/621 lượt, không tính lượt bị hủy, 09/10–26/12; 636 lượt tính cả bị hủy) |
| Kiểm thử tải NFR-04 (`tests/load/load_test.py`) | đạt: 20 người p95 476 ms, 50 người p95 1 400 ms, lỗi 0% (bản build production trên Docker, 20/12; lần đo 28/11: 415 ms / 1 183 ms); chưa đo trên VPS |
| Độ chính xác OCR trên bản build production (20/12) | 98,8% ký tự / 27 trang (24 trang mẫu + 3 trang scan thật 98,2%), WER 3,95%; trích xuất số hiệu 24/24; gợi ý danh mục 6/6; OCR 2,2–4,3 s/trang |
| Kiểm thử hộp đen (môn Kiểm thử phần mềm, 14–20/12) | 99 test case, 88 đạt lần chạy đầu; 12 lỗi trên Jira: cả 12 đã sửa và kiểm thử lại đạt — 10 lỗi ở PR #76, #77; BUG_QL_02, BUG_TK_01 mở lại 1 lần, sửa xong 21/12 (kiểm thử lại trên bản build production) |

## 2. Truy vết yêu cầu → hiện thực → test

| Mã | Backend | Frontend | Test chính |
|---|---|---|---|
| FR-01 | auth (login: khóa sau 5 lần sai; password_reset: link qua email), users | features/auth (PasswordResetPages: /forgot-password, /reset-password/:token), admin/UsersPage (lọc vai trò/phòng ban/trạng thái, đăng xuất mọi thiết bị) | test_auth.py (401/403/429, CSRF, Origin, khóa user thu hồi session); test_v017_login_lockout.py; test_v07_admin_account.py (thu hồi phiên, đặt lại mật khẩu thu hồi phiên) |
| FR-02 | categories | admin/CategoriesPage | test_admin.py (ngừng dùng không chọn được, tài liệu cũ vẫn hiển thị) |
| FR-03 | documents/upload, file_inspector | documents/UploadPage | test_documents.py (415, 413, lỗi storage không tạo job) |
| FR-04 | jobs/runner, ocr/run_ocr, beat requeue, dừng job, OCR vùng ảnh | jobs/JobStatus (poll 2s), nút Dừng | test_ocr_jobs.py (retry không trùng, needs_review, engine lỗi, job treo); test_v010_cancel_job.py; test_v09_ocr_regions.py; test_ocr_vietnamese.py |
| FR-05 | ocr/editor | ocr/EditorPage (409 giữ draft; v0.13 mức 1: editorUtils, tô sáng dòng, tìm/thay, hoàn tác, nháp tự lưu) | test_editor_search.py; EditorForm.test.tsx, editorUtils.test.ts; e2e 409 |
| FR-06 | search (FTS PostgreSQL / substring SQLite, không dấu; v0.13 khớp cả tên, `title_match`) | search/SearchPage | test_editor_search.py (test_search_matches_title); e2e |
| FR-07 | documents/manage (lọc approval_status), purge (beat; v0.15 xóa cả audit_logs của tài liệu, không ghi dòng purge) | documents/TrashPage (v0.21: Chờ khôi phục / Nhật ký đã xóa vĩnh viễn, Xóa ngay, Dọn sạch); DocumentsListPage (cột/lọc duyệt khi workflow bật); BackToList (quay lại giữ bộ lọc) | test_documents.py (410 quá hạn, purge giữ audit, bỏ qua job đang chạy); test_v020_trash_admin.py (Xóa ngay, Dọn sạch, nhật ký); test_v07_jobs_documents.py; DocumentsListPage.test.tsx |
| FR-08 | dashboard (stats: job OCR mới nhất, date_from/date_to), audit | dashboard (Chart.js, PeriodFilter), admin/AuditPage | test_editor_search.py, test_admin.py |
| FR-09 | users/application/account, auth/presentation/account_router (`/api/account`) | features/account (/account), notifications/NotificationsPage (/notifications) | test_v07_admin_account.py (sai mật khẩu 400, 429 kể cả khi đúng, xoay phiên + thu hồi phiên khác); AccountPage.test.tsx |
| FR-10 | users/application/departments | admin/DepartmentsPage | test_v07_admin_account.py (trùng mã 409, còn dùng 409 DEPARTMENT_IN_USE, chỉ Admin ghi) |
| FR-11 | jobs: GET /api/jobs (phạm vi qua `documents.department_document_ids` — chỉ tài liệu đang dùng, thùng rác không hiện), `is_stale` + `requeue_count` do beat ghi | jobs/JobsPage (/jobs) | test_v07_jobs_documents.py (phạm vi theo vai trò, lọc, đánh dấu job kẹt kể cả sau khi beat gửi lại); test_ocr_jobs.py::test_job_queue_hides_trashed_documents; test_v0212_job_controls.py (Chạy lại/Dừng theo loại job, dọn vùng tạm lô nhập); JobsPage.test.tsx |
| FR-12 | users/domain/roles, documents/policies (VIEWER) | admin/RolesPage | test_v07_roles.py; RolesPage.test.tsx |
| FR-13 | documents/domain/policies (tách phạm vi xem / phạm vi phòng ban), queries (_view_clause, department_document_ids), application/sharing; GET/PUT /api/documents/{id}/sharing; GET /api/users/lookup; migration 0108 | documents/sharing: ShareDialog (3 chế độ, chip phòng ban, ô tìm người kiểu combobox), ShareModeBadge; nút Chia sẻ ở chi tiết; "Được chia sẻ với tôi" ở danh sách | test_v08_sharing.py: ma trận 9 người × chế độ × trạng thái xuất bản, policy khớp SQL; chia sẻ không mở quyền quản lý/duyệt/duyệt mượn; 14 mutation đều bị bắt; ShareDialog.test.tsx, DocumentDetailPage.test.tsx; e2e test_share_published_document_across_departments |
| D-10 | documents (category_source, "Chưa phân loại"), classification tự áp dụng sau OCR; imports (Danh mục gợi ý cho cả lô) | UploadPage, imports, SuggestionsTab | test_v09_auto_category.py, test_imports_auto_category.py; SuggestionsTab.test.tsx; e2e test_auto_category_on_upload, test_import_auto_category_with_metadata |
| D-11 | documents/domain/policies (EDIT, REPROCESS, DELETE, RESTORE, CANCEL_JOB, SUBMIT, WITHDRAW, SHARE), `DocumentOut.permissions`, workflow withdraw/return (migration 0110); rollback P2-09 không bị giới hạn | nút theo `permissions`, thông báo lý do khóa, Rút lại / Trả lại | test_v012_permissions.py; e2e test_review_locks_editing_d11 |
| P2-01 | workflow | workflow (nút, lịch sử, /reviews) | test_p2_workflow.py; e2e |
| P2-02 | search/highlight_module | highlight (pageOverlays) | test_p2_versions_highlight.py; HighlightOverlay.test.tsx; e2e |
| P2-03 | ocr/handwriting_module (queue ocr_hw, worker chính nhận cả ocr_hw); engine VietOCR (auto) | handwriting (uploadFields ở trang tải lên và nhập hàng loạt, reprocess) | test_p2_handwriting.py; test_worker_profiles.py; test_eval_handwriting.py (đo từ bản sửa trong app) |
| P2-04 | extraction (job EXTRACT, UNIQUE) | extraction (tab) | test_p2_extraction_classification.py |
| P2-05 | classification (job CLASSIFY, scikit-learn TF-IDF + Logistic Regression) | classification (tab) | test_p2_extraction_classification.py, test_v09_auto_category.py, SuggestionsTab.test.tsx |
| P2-06 | ocr/versions_module (difflib) | versions (editorTools) | test_p2_versions_highlight.py; e2e |
| P2-07 | borrowing + notifications (beat nhắc quá hạn) | borrowing, notifications (chuông) | test_p2_borrowing.py, test_p2_workflow.py |
| P2-08 | imports (job BULK_IMPORT, ZIP an toàn; v0.15 chỉ manifest.csv, bắt buộc) | imports | test_p2_imports.py, test_imports_auto_category.py; e2e |
| P2-09 | rollback | rollback (auditRowActions) | test_p2_rollback.py; e2e |
| FR-14 | settings (system_settings, beat purge_audit; v0.18 email_config; v0.19 job_retention_days; v0.21 trash_log_retention_days); documents đọc thời hạn thùng rác | admin/SettingsPage (/admin/settings), admin/EmailSettings | test_v013_retention.py, test_v017_email_settings.py; SettingsPage.test.tsx |
| FR-15 | documents/application/attachments, domain/attachments (loại file); imports/domain/bundles (manifest.csv) | documents/AttachmentsTab, UploadPage, imports | test_v013_attachments.py, test_v013_import_bundles.py; AttachmentsTab.test.tsx |
| FR-16 | documents/upload (upload_merged, merge_files), infrastructure/merge (PyMuPDF) | documents/UploadPage (chọn nhiều, sắp thứ tự) | test_v013_merge_upload.py; UploadPage.test.tsx |
| FR-17 | analytics (daily_activity_stats, beat refresh_activity_stats, export CSV) | admin/AnalyticsPage (/admin/analytics, Chart.js) | test_v013_analytics.py; AnalyticsPage.test.tsx |
| FR-18 | sharing (share_links, OTP + phiên xem trong session store, job EMAIL), shared/email (EmailSender SMTP) | documents/sharing/ExternalShareDialog, PublicSharePage (/s/:token) | test_v013_external_share.py; ExternalShare.test.tsx |
| D-12 | borrowing/locations (Kho chung, declare_on_submit), shared/submit_hooks; requests chặn bản nháp | workflow (hộp thoại bản cứng khi Gửi duyệt), borrowing (tab, Kho lưu trữ) | test_p2_borrowing.py (3 test D-12); components.test.tsx |
| FR-19 | documents/domain/validity, application/validity (beat validity_tasks, nhắc qua Notifier + EmailSender), hook gửi duyệt; workflow approve; search, sharing, imports | shared/components/validity, documents/ValidityDialog, workflow (hộp thoại gửi duyệt/duyệt), danh sách, tìm kiếm, /s/:token | test_v014_validity.py; ValidityDialog.test.tsx, components.test.tsx |
| FR-20 | workflow/approvals.bulk (POST /api/reviews/bulk), hàng chờ include_expired | workflow/ReviewsPage | test_v014_bulk_review.py; ReviewsPage.test.tsx |
| FR-21 | guides (domain/files kiểm tra định dạng, application/manage, router /api/guides); migration 0118 | features/guide (/guide): bảng, tìm kiếm, hộp thoại tải lên/sửa (Admin) | test_v016_guides.py, GuidePage.test.tsx |
| D-15, D-16 | audit/retention (log vận hành; delete_for_document), jobs/retention (purge_old_jobs 30 ngày) | admin/SettingsPage (ghi chú phạm vi xóa) | test_v013_retention.py, test_documents.py, test_v014_job_retention.py |
| NFR-09 | registry + cờ | registry.ts | toàn bộ test chạy lại với `TEST_FEATURES=all`; test_p2_flags.py; registry.test.ts |
| NFR-03 | `infra/backup/backup.sh` (service `backup`, `restore`) | — | CI `compose`: sao lưu → xóa tài liệu và file → khôi phục → app chạy lại |

## 3. Chênh lệch so với đặc tả

Nguyên tắc: code đã đúng thực tế thì hợp thức hóa vào đặc tả; chỗ code còn thiếu thì sửa code. Mỗi lần đổi đặc tả là
một PR riêng trước PR hiện thực.

### 3.1 Đã xử lý ở v0.6 (16/10/2026)

| # | Chênh lệch (v0.5) | Quyết định v0.6 | Ở đâu |
|---|---|---|---|
| 1 | Cột ngoài ERD ở bảng P2: `document_approvals.created_at`, `borrow_requests.purpose/created_at`, `notifications.created_at` | Đưa vào ERD | SDD §6; file 3 Hình 8 (vẽ lại), bảng thực thể |
| 2 | `notifications` gộp nội dung vào `title`, không có link | **Sửa code**: migration `0106` thêm `message`, `link_url`; workflow/borrowing truyền link; chuông React mở đúng `link_url` (thông báo cũ vẫn suy từ `type`) | SDD §6, §7.2; file 3 ERD |
| 3 | `processing_jobs.document_id` cho phép NULL | Ghi nhận (job cấp lô BULK_IMPORT) | SDD §6, P2-08; file 3 ERD, UC-23 |
| 4 | 5 endpoint + `DocumentOut.job_id` ngoài SDD | Đưa vào SDD §7 (đánh dấu `++`) | SDD §7.1, §7.2 |
| 5 | P2-01 "rejected → draft" | Chốt `rejected → pending_review` bằng `submit` (bỏ bước draft trung gian) | SDD P2-01; file 3 UC-13, UC-14 |
| 6 | P2-05 scikit-learn | Ghi vào tiêu chí (TF-IDF + Logistic Regression, `CLASSIFY_MIN_SCORE` 0,3 cho gợi ý cao nhất) | SDD P2-05; file 2 §3; file 3 UC-22 |
| 7 | Giới hạn highlight P2-02 | Ghi là giới hạn chấp nhận | SDD P2-02; file 3 UC-19 |
| 8 | D-02 còn mở | **Chốt**: chủ sở hữu + cùng phòng ban; Admin xem tất cả; xuất bản không mở rộng phạm vi (v0.8 bổ sung chia sẻ FR-13) | SDD §3, §11; file 2 §6; file 3 UC-05a, UC-15 |
| 9 | Dashboard chỉ đếm job OCR | Ghi vào FR-08 | SDD FR-08; file 3 UC-07 |
| 10 | Phạm vi rollback P2-09 | Ghi rõ loại hỗ trợ + 422 `ROLLBACK_NOT_SUPPORTED` + API xem trước | SDD P2-09, §7.2; file 3 UC-08b |
| + | `documents.department_id` có trong DB nhưng ERD v0.5 không vẽ | Vẽ lên ERD (căn cứ của D-02) | file 3 Hình 8 |

Script CSDL v0.5 thực ra chỉ có phần MVP (revision 0001); từ v0.6 script sinh lại từ Alembic (v0.21: `0001…0121`, 24 bảng).

### 3.2 Quyết định chốt sau v0.6

| Mã | Quyết định | Phiên bản |
|---|---|---|
| D-07, D-08 | Vai trò Người dùng thông thường (chỉ xem tài liệu đã xuất bản của phòng ban mình); nhóm quyền cố định theo vai trò | v0.7 |
| D-09 | Chia sẻ chỉ mở quyền xem; duyệt, xuất bản, duyệt mượn giới hạn ở Kiểm duyệt viên phòng ban của tài liệu | v0.8 |
| D-10 | Mặc định Danh mục gợi ý khi tải lên; "Chưa phân loại" là danh mục hệ thống, không chọn tay, không bao giờ được gợi ý | v0.9 |
| D-11 | Nháp/Bị từ chối: người tải lên sửa; Chờ duyệt/Đã duyệt/Đã hủy xuất bản: Kiểm duyệt viên phòng ban hoặc Admin sửa, không chạy lại OCR; Đã xuất bản: không ai sửa; Khôi phục từ nhật ký (P2-09) không bị giới hạn | v0.12 |
| FR-11 | Hàng đợi xử lý không hiện job của tài liệu trong thùng rác (trước ghi "kể cả trong thùng rác") | v0.12 (sửa 02/11) |
| D-12 | Gửi duyệt hỏi bản cứng (có → kho/kệ; không → Kho chung, không mượn được); chỉ mượn tài liệu đã xuất bản; chủ sở hữu, Kiểm duyệt viên, Admin sửa vị trí sau xuất bản | v0.13 |
| D-13 | Chia sẻ ra ngoài: chỉ tài liệu đã xuất bản, link ≤ 24 giờ, OTP gửi tới email người nhận, thu hồi được; email qua SMTP (Gmail app password) | v0.13 |

| D-14 | Hiệu lực tài liệu 4 trạng thái; khai báo khi gửi duyệt; sau duyệt/xuất bản chỉ Kiểm duyệt/Admin đổi, bắt buộc lý do; hết hạn sau 23:59 ngày hết hạn; nhắc trước 7 ngày; ẩn mặc định | v0.14 |
| D-15 | Lịch sử thay đổi của tài liệu còn tồn tại không bị dọn theo thời hạn audit; chỉ dọn log vận hành | v0.14 (sửa v0.15) |
| D-16 | Job đã kết thúc giữ 30 ngày; tài liệu xóa vĩnh viễn không giữ nhật ký; nhập hàng loạt chỉ theo manifest.csv | v0.15 |
| D-17 | Tài liệu hướng dẫn sử dụng lưu bảng riêng `guide_documents` (không OCR, phòng ban, duyệt); xóa mềm tài liệu thì yêu cầu mượn đang chờ tự bị từ chối, yêu cầu đã duyệt vẫn ghi nhận trả | v0.16 |
| D-18 | Sai mật khẩu 5 lần liên tiếp thì khóa tài khoản (đếm trong `users`); quên mật khẩu bằng link email 30 phút, dùng một lần, chỉ lưu băm; tài khoản do Admin khóa không tự mở bằng email | v0.17 |
| D-19 | Xóa tài liệu đang có mượn phải xác nhận; tài liệu đã xuất bản không xóa được (kể cả Admin); Admin Xóa ngay, Dọn sạch thùng rác; nhật ký đã xóa vĩnh viễn ở bảng riêng `trash_entries`; xóa CSDL trước rồi mới xóa file | v0.19–v0.21 |
| D-20 | Chỉ job OCR, trích xuất trường, gợi ý danh mục được Chạy lại/Dừng; lô nhập không giữ file tạm sau khi kết thúc | v0.21 |

Các điểm hiện thực đã ghi vào đặc tả v0.15: gửi duyệt lại giữ hiệu lực đã khai báo; xuất bản không kiểm lại hiệu lực;
hàng chờ duyệt chỉ có cột hiệu lực (vị trí bản cứng ở trang chi tiết, vì module workflow không phụ thuộc borrowing);
"Duyệt và xuất bản" mà bước xuất bản lỗi thì tài liệu giữ trạng thái Đã duyệt. Quy ước thư mục của v0.13 đã bỏ ở v0.15.

## 4. Việc còn lại

| Việc | Cần gì | Công cụ có sẵn |
|---|---|---|
| **NFR-08** báo cáo độ chính xác OCR chính thức | tập test thật: scan rõ, scan khó, chữ viết tay, ≥ 30 trang mỗi loại (tách tập phát triển để hiệu chỉnh ngưỡng) | `eval/ocr_eval.py`. Hiện có: scan thật 3 trang 98,2% (`vgg_seq2seq`) / 99,1% (`vgg_transformer`); trang tổng hợp 99%+ (GUIDE 9.1) |
| Hiệu chỉnh `NEEDS_REVIEW_THRESHOLD` | ≥ 30 trang thật (độ tin cậy VietOCR ~86, thấp hơn PaddleOCR dù đúng hơn) | `eval/calibrate_threshold.py` |
| **P2-03** kiểm chứng chữ viết tay > 70% (D-06) | mẫu chữ viết tay thật: tải lên (tick "Tài liệu viết tay"), sửa text cho đúng trong OCR Editor | VietOCR đã sẵn trên demo và Docker (GUIDE 4.3); đo bằng `eval/handwriting_from_app.py` |
| **P2-04, P2-05** precision/recall trích xuất, top-1 phân loại | tập mẫu có nhãn | `eval/extraction_eval.py`, `eval/classification_eval.py` |
| **D-01** chốt giới hạn file/trang | đo trên máy triển khai | biến `MAX_UPLOAD_MB` (25), `MAX_PAGES` (100), `MAX_MERGE_FILES` (20), `MAX_ATTACHMENTS` (20) |
| **FR-18** thử gửi email thật | tài khoản Gmail + app password trong `.env` (GUIDE 4.4); `PUBLIC_BASE_URL` trỏ đúng địa chỉ người nhận mở được | đã test bằng sender giả; Mailpit cho thử local |
| Email chờ OCR | job `EMAIL` dùng chung worker với OCR nên thư/OTP có thể đến chậm khi đang OCR tài liệu dài | tách hàng đợi `mail` + worker nhẹ nếu cần |
| Nội dung trang Hướng dẫn sử dụng (FR-21) | Admin tải bản hướng dẫn lên trang (đã soạn sẵn `document/6 - Huong_dan_su_dung_he_thong.docx`; bổ sung ảnh chụp màn hình nếu cần) | chức năng tải lên đã có (#59) |
| Ngưỡng "dòng tin cậy thấp" trong OCR Editor | cố định 0,8 — cần dữ liệu thật để chỉnh | `editorUtils.ts` (`LOW_SCORE`) |
| Bắt buộc CI xanh trước khi merge | ruleset `protect-main` đã có (PR + 1 approve, squash) nhưng **chưa có** *Require status checks*; các PR đến nay merge bằng quyền bypass của Admin, chưa có review chính thức trên GitHub | GUIDE 7.1 (danh sách check nên bật) |
| Cảnh báo uptime production | dịch vụ theo dõi bên ngoài (vd. UptimeRobot) gọi `/health` | production và CD đã chạy (#63, docs/DEPLOY.md) |
| **Thực nghiệm người dùng** (rubric TC2.7) | ≥ 10 người thuộc nhóm mục tiêu, đo SUS, một vòng cải tiến và đo lại | `docs/user-testing/` (kịch bản, phiếu SUS, `sus_score.py`) |
| Kiểm thử tải NFR-04 trên production | chọn giờ ít người dùng (đã đo trên Docker local, đạt) | `tests/load/load_test.py`, kết quả `tests/load/results/` |
| AI Usage Log phần PR #1–#28, bản cam kết KPI, sổ tiến độ | nhóm tự điền | `docs/AI_USAGE_LOG.md`, `document/Checklist_cai_tien_theo_Rubric.docx` |
| Chép bản sao lưu ra ngoài máy | tùy nơi triển khai (ổ ngoài, cloud) | `BACKUP_DIR` (GUIDE 6.4) |

## 5. Đã kiểm chứng khi chạy thật

- **Redis/Docker (06/10/2026):** Smart App Control đã tắt. Chạy Redis + worker + beat trong Docker
  (`docker-start.cmd`, GUIDE mục 6) và gia cố cho Redis thật: tập session của user được gia hạn cùng session
  (trước đây khóa tài khoản có thể không thu hồi được session), bộ đếm rate limit INCR+EXPIRE NX nguyên tử,
  client Redis có timeout + API trả 503 khi mất Redis, visibility timeout broker ≥ 2×JOB_STALE_SECONDS,
  gửi job thử lại ngắn rồi báo QUEUE_UNAVAILABLE, worker `-P solo`, healthcheck/depends_on compose sửa lại,
  volume model OCR đúng quyền, `.dockerignore` gốc. CI: test backend trên Redis thật (`TEST_REDIS_URL`) và
  workflow `compose.yml` (build → up → E2E qua Nginx).
  **Đã chạy thật trên Docker Desktop 4.94 / WSL2:** build + up lần đầu thành công; smoke test, E2E qua Nginx; backend
  trên Redis thật. Thử sự cố:

  | Tình huống | Kết quả |
  |---|---|
  | Restart Redis | session còn nguyên (AOF) |
  | Redis treo (pause) / dừng hẳn | API trả 503 `SERVICE_UNAVAILABLE` sau ~4s / ~8s (tra DNS), tự hồi phục |
  | Worker tắt khi upload | job chờ trong Redis, xử lý ngay khi worker lên |
  | Kill worker giữa lúc OCR 8 trang | worker lên lại nhận lại job bỏ dở, xong sau 88s, attempt=2, không trùng kết quả |
  | Tạo lại container api (deploy) | Nginx nối lại sau ~2s |

  Lỗi tìm ra nhờ chạy thật và đã sửa: (1) job `processing` của worker chết chỉ được nhận lại sau visibility
  timeout Redis (~1 giờ) → worker khởi động nhận lại job dở của chính host (`release_orphaned_jobs`) + beat gửi
  lại job processing quá `JOB_STALE_SECONDS`; (2) Nginx giữ IP cũ của api → 502 sau mỗi lần deploy → `resolver`
  Docker; (3) healthcheck web luôn unhealthy (localhost → IPv6); (4) Redis treo làm request chờ 10s → timeout 2s.
  Lưu ý: cookie session `Secure` ở production — trình duyệt chấp nhận qua http://127.0.0.1, công cụ như httpx thì không.
  Demo mục 3 vẫn dùng session bộ nhớ + broker PostgreSQL (không cần Docker).
- **CI (từ 10/10/2026):** repo github.com/mowazee/ProjectB_TLCN (public từ 13/10); 4 workflow. Lần chạy đầu phát
  hiện và đã sửa: `.gitignore` bỏ sót `backend/app/shared/storage/`; phiên bản thư viện CI ≠ máy dev (→
  `backend/constraints.txt`); health không nhận HEAD; openapi.json không ổn định; e2e dùng cờ "all"; bandit assert.
  Ruleset `protect-main` chặn push thẳng/force-push vào `main`, bắt PR + 1 approve, chỉ squash merge (GUIDE 7.1).
- **Test chập chờn (sửa ở PR #4):** `App.test.tsx` do sau đăng nhập có hai lần điều hướng chồng nhau làm trang đích
  mount 2 lần (lỗi app, test giờ đếm số lần mount); E2E `test_rollback_from_audit` do ba race trong test.
- **Sao lưu/khôi phục (16/10/2026):** thử thật trên project Docker tách biệt: sao lưu OK, phát hiện thiếu file (WARN),
  từ chối khi thiếu `--yes`/còn kết nối, khôi phục sau sự cố từ bản cũ nhất, lịch hằng ngày đúng giờ. Lần thử đầu bắt
  được 2 lỗi của script (biến hàm sh toàn cục làm khôi phục nhầm bản; dọn bản cũ xóa mất bản đang cần) — đã sửa.
- **Giao diện (16–17/10/2026):** sửa kèm nút menu mobile hiện trên desktop và cột thao tác lệch hàng bảng. Nền tối:
  màu biểu đồ kiểm tra bằng validator trên đúng màu nền thẻ của app (sáng `#ffffff`, tối `#111827`); trang scan giữ nền
  trắng ở cả hai chế độ (là nội dung); script đặt giao diện là file tĩnh `theme-init.js` vì CSP của Nginx chặn script inline.
- **OCR tiếng Việt (21/10/2026):** model PaddleOCR `latin_PP-OCRv5_mobile_rec` không có chữ có dấu chồng ("CỘNG HÒA XÃ
  HỘI" → "CNG HOÀ X HI" mà độ tin cậy vẫn ~97%) → chuyển chữ in sang VietOCR; khi đo phát hiện bước chống nghiêng xoay
  cùng chiều làm góc nghiêng nhân đôi — sửa riêng lỗi này đưa scan thật từ 92% lên 98% (GUIDE mục 9).
- **Chữ viết tay trên Docker (02/11/2026):** job chữ viết tay đứng "Đang chờ" vì bản Docker cũ cần `-Hw` mới bật
  `worker-hw` → worker chính nhận luôn `ocr_hw` (#26). Đo engine chữ viết tay trên trang chữ in: 45–100 s/trang → 22–27
  s/trang, độ chính xác 98,6% → 99,1%; worker nạp cả hai engine tốn thêm ~0,9 GB RAM.
- **Hàng đợi xử lý (02/11/2026):** tài liệu đã xóa vẫn hiện trong Hàng đợi và cho Chạy lại OCR → báo lỗi không tìm thấy
  tài liệu → chỉ hiện job của tài liệu đang dùng (#27). Dọn dữ liệu thử trên Docker: 3 danh mục tạm `TAM-*` và 5 tài
  liệu trong thùng rác đi kèm (giữ nhật ký).
- **Build Docker (02/11/2026):** `-Build` đứng lâu ở bước `pip install` vì cache build bị Docker tự dọn và mạng tới PyPI
  chậm (~240–480 kB/s; PyTorch tải nhanh). `ARG WITH_HW` trong `backend/Dockerfile` khai báo trước bước pip chung làm
  image api/beat và worker tải thư viện hai lần song song → dời xuống sau bước đó (GUIDE 6.2).

### Lịch sử PR

| PR | Ngày merge | Nội dung |
|---|---|---|
| #1 | 09/10 | CI: sửa các lỗi của lần chạy đầu |
| #2 | 16/10 | Hướng dẫn quy trình Git, GitHub và CI |
| #3 | 16/10 | Đặc tả v0.6: xử lý 10 chênh lệch so với hiện thực |
| #4 | 16/10 | NFR-03 sao lưu/khôi phục tự động + sửa 2 test chập chờn |
| #5 | 16/10 | Thiết kế lại giao diện, thêm icon (lucide-react) |
| #6 | 16/10 | Giao diện nền tối + cập nhật tài liệu |
| #7 | 17/10 | P2-03: OCR chữ viết tay bằng VietOCR + đo độ chính xác từ app |
| #8 | 18/10 | GUIDE mục 9 — kế hoạch cải thiện OCR tiếng Việt có dấu |
| #9 | 18/10 | Đặc tả v0.7: phân hệ quản trị, tài khoản, vai trò Người dùng thông thường |
| #10 | 18/10 | FR-12: vai trò Người dùng thông thường, trang Nhóm quyền |
| #11 | 18/10 | FR-09, FR-10: tài khoản của tôi, thông báo, phòng ban, thu hồi phiên |
| #12 | 18/10 | FR-11, FR-07: hàng đợi xử lý, trạng thái duyệt, nút quay lại, menu gom nhóm |
| #13 | 18/10 | Đặc tả v0.8: chia sẻ tài liệu đã xuất bản (FR-13) |
| #14 | 18/10 | FR-13 backend (migration 0108) |
| #15 | 18/10 | FR-13 giao diện (hộp thoại Chia sẻ, Được chia sẻ với tôi) |
| #16 | 21/10 | Đặc tả v0.9: danh mục tự động khi tải lên (D-10), OCR vùng ảnh |
| #17 | 21/10 | FR-04: OCR vùng ảnh, văn bản ký số, dừng OCR, model OCR nhanh (SDD v0.10) |
| #18 | 21/10 | D-10: danh mục tự động khi tải lên, tab Gợi ý danh mục thiết kế lại |
| #19 | 21/10 | E2E không sinh danh mục TAM-xxxxx; sửa tab Gợi ý danh mục khi job xong quá nhanh |
| #20 | 21/10 | OCR: đọc đúng dấu tiếng Việt cho chữ in (VietOCR, lọc ký tự lạ, sửa chống nghiêng) |
| #21 | 21/10 | Đặc tả v0.11: OCR chữ in tiếng Việt bằng VietOCR |
| #22 | 23/10 | P2-08: nhập hàng loạt có Danh mục gợi ý; metadata.csv thêm category, document_code |
| #23 | 23/10 | Demo: mật khẩu admin không lấy nhầm `DEMO_ADMIN_PASSWORD` của Docker |
| #24 | 26/10 | Đặc tả v0.12: D-11 quyền sửa; nhập hàng loạt có Danh mục gợi ý |
| #25 | 26/10 | D-11: quyền sửa theo chủ sở hữu và trạng thái duyệt; Rút lại, Trả lại |
| #26 | 02/11 | P2-03: worker chính nhận `ocr_hw`, bỏ `-Hw`; engine chữ viết tay chia dòng, dùng chung model dò dòng |
| #27 | 02/11 | FR-11: Hàng đợi xử lý không hiện job của tài liệu trong thùng rác |
| #28 | 02/11 | Cập nhật README, GUIDE, SUMMARY; Dockerfile dùng chung lớp thư viện cho api và worker |
| #29 | 10/11 | Đặc tả v0.13: FR-14…FR-18, D-12, D-13; vẽ lại Hình 1, Hình 8, thêm Hình 2b |
| #30 | 10/11 | FR-06: tìm theo nội dung khớp cả tên tài liệu |
| #31 | 10/11 | D-12: khai báo bản cứng khi gửi duyệt, Kho chung, chặn mượn bản nháp |
| #32 | 10/11 | FR-14: cấu hình thời gian lưu thùng rác và audit log |
| #33 | 10/11 | FR-05: OCR Editor mức 1 |
| #34 | 10/11 | FR-16: tải lên nhiều ảnh/PDF gộp thành một tài liệu |
| #35 | 10/11 | FR-17: thống kê hoạt động theo người dùng, phòng ban, thời gian |
| #36 | 10/11 | FR-15: tài liệu đi kèm, tải cả bộ, nhập hàng loạt theo bộ hồ sơ |
| #37 | 10/11 | FR-18: chia sẻ ra ngoài bằng link + OTP email |
| #38 | 10/11 | Cập nhật README, GUIDE, SUMMARY và script CSDL theo SDD v0.13 |
| #39 | 11/11 | Đặc tả v0.14: FR-19, FR-20, D-14, D-15 |
| #40 | 11/11 | D-15: dọn audit chỉ xóa log vận hành |
| #41 | 11/11 | FR-19: hiệu lực tài liệu |
| #42 | 11/11 | FR-20: duyệt, xuất bản, từ chối hàng loạt |
| #43 | 11/11 | Hàng đợi lưu 30 ngày, xóa vĩnh viễn không giữ nhật ký, nhập hàng loạt chỉ theo manifest.csv, trang Hướng dẫn sử dụng |
| #44 | 11/11 | Đặc tả v0.15, README, GUIDE, SUMMARY, script CSDL; nhập hàng loạt gộp nhiều file qua `file_name`, file mẫu ZIP kèm hướng dẫn |
| #45 | 11/11 | Beat dọn mỗi giờ (thùng rác quá hạn không bị kẹt sau khi build lại), dọn nhật ký sót của tài liệu đã xóa; Nhật ký hệ thống lọc theo tên người dùng/tài liệu, hành động gần đúng; Hàng đợi ghi rõ lưu 30 ngày |
| #46 | 11/11 | Nhật ký hệ thống: thêm cột Tên tài liệu (liên kết tới tài liệu), khớp với ô lọc Tài liệu |
| #47 | 28/11 | CI: gitleaks, Trivy, chặn pip-audit/npm audit, báo cáo độ phủ, image phiên bản GHCR; CONTRIBUTING, nợ kỹ thuật, mẫu PR/báo lỗi; Nginx không quyền root; SonarCloud |
| #48 | 28/11 | Kế hoạch kiểm thử, kiểm thử tải, sơ đồ context/component, từ điển dữ liệu, business rules, AI Usage Log, bộ thực nghiệm SUS; sửa E2E chập chờn (#56) |
| #57 | 28/11 | Xử lý 30 issue SonarCloud |
| #58 | 28/11 | Đồng bộ README, SUMMARY, GUIDE đến PR #57 |
| #59 | 28/11 | FR-21: Admin tải lên tài liệu hướng dẫn sử dụng; P2-07: yêu cầu mượn của tài liệu đã xóa không còn bị treo |
| #60 | 28/11 | Kiểm thử tải NFR-04 trên Docker (đạt), sửa script gửi cookie phiên |
| #61 | 28/11 | Đặc tả v0.16 (file 0, 2, 3, 4), từ điển dữ liệu, business rules, README, GUIDE, SUMMARY |
| #62 | 28/11 | Khóa tài khoản sau 5 lần sai, quên mật khẩu qua email, xác nhận mượn khi xóa tài liệu (v0.17.0) |
| #63 | 04/12 | CD lên server, docs/DEPLOY.md (v0.17.0) |
| #64 | 05/12 | OCR: bỏ ký tự NUL trong lớp chữ PDF và bản sửa OCR (v0.17.1) |
| #65 | 05/12 | Admin cấu hình email (SMTP) trên giao diện (v0.18.0) |
| #66 | 06/12 | Tổng quan đếm job theo job OCR mới nhất (v0.18.1) |
| #67 | 06/12 | Lọc thời gian Tổng quan, cấu hình lưu hàng đợi, ZIP có thư mục bọc ngoài, chặn xóa tài liệu đã xuất bản (v0.19.0) |
| #68 | 08/12 | OCR: điểm NaN; Admin xóa vĩnh viễn ngay, dọn thùng rác (v0.20.0) |
| #69 | 08/12 | Nhật ký thùng rác, job treo không chặn dọn, tự xoay trang scan (v0.21.0) |
| #70 | 08/12 | Xóa ngay/Dọn sạch trên PostgreSQL (trigger audit), xóa CSDL trước file, sửa build máy dev (v0.21.1) |
| #71 | 08/12 | Nguồn dự phòng VietOCR khi vocr.vn lỗi chứng chỉ (v0.21.1) |
| #72 | 08/12 | Chạy lại/Dừng chỉ job OCR, trích xuất, phân loại; lô nhập không giữ file tạm; HTTPS (v0.21.2) |
| #73 | 11/12 | Đặc tả v0.21 (file 0, 2, 3, 4) khớp code đến PR #72; README, SUMMARY, GUIDE; hướng dẫn sử dụng (file 6) |
| #74 | 17/12 | Rút lại chỉ khi Chờ duyệt; tab Chờ xuất bản; ẩn job quá hạn; mặc định hiện tài liệu hết hiệu lực (v0.21.3) |
| #75 | 19/12 | Form Duyệt có danh mục + mục kiểm tra; lý do từ chối mượn; nhãn Trả lại – Hủy xuất bản; lọc Tài liệu theo thời gian (v0.22.0) |
| #76 | 19/12 | Cảnh báo tài liệu trùng, cảnh báo xác nhận trường, lý do từ chối duyệt, lịch sử phiếu mượn, trang không có quyền, ngày dd/mm/yyyy, giờ email theo giờ Việt Nam |
| #77 | 19/12 | Tên hệ thống mới, tên thành viên ở đăng nhập, Lô gần đây 5 lô từ máy chủ, ô chọn ngày dd/mm/yyyy (v0.24.0) |
| #78 | 19/12 | Tên hệ thống ở thanh bên ngắt 2 dòng |
| #79 | 19/12 | Xóa thông báo của tài liệu đã xóa, tự dọn thông báo đã đọc, hiện phiên bản hệ thống; đặc tả v0.25 bản chính thức (v0.25.0) |
| #80 | 20/12 | Deploy dọn image phiên bản cũ trước khi pull (VPS hết đĩa) (v0.25.1) |
| #81 | 20/12 | Đồng bộ tài liệu đến PR #80: từ điển dữ liệu, sơ đồ ngữ cảnh/thành phần, kết quả kiểm thử 20/12 |
| #82 | 21/12 | Sửa BUG_TK_01, BUG_QL_02; E2E không phụ thuộc dữ liệu có sẵn; tài liệu SonarCloud xanh (v0.25.2) |
| #83 | 21/12 | Đồng bộ tài liệu đến v0.25.2 |
| #84 | 25/12 | Sửa 68 lỗi kiểm thử hộp đen (TC_FAIL, TC_FAIL2), migration 0125, Pillow 13 (v1.0.0) |
| #85 | 25/12 | Đồng bộ tài liệu đến v1.0.0; script CSDL (file 4) thêm 0125 |
| #86 | 26/12 | Đặc tả v1.0.0 (file 0–4): D-23, D-24, file 3 mục II.K, luồng 10, Hình 8e |
| #87 | 26/12 | Sửa BUG-20 còn trên production: migration 0126 dọn thông báo gửi nhầm; đồng bộ tài liệu v1.0.1, VPS VNPT (v1.0.1) |
| #88 | 01/01 | Chặn xóa tài liệu chờ duyệt/chờ xuất bản, khôi phục về Nháp (migration 0127); chọn số dòng mỗi trang; nhật ký 30 ngày; bộ lọc mặc định Tất cả; danh sách tài liệu ở Thống kê (v1.1.0) |
| #89 | 01/01 | Cảnh báo sắp hết hiệu lực: báo thêm Kiểm duyệt viên phòng ban, nhắc lại khi còn 1 ngày (migration 0128), nhãn, bộ lọc, thẻ Tổng quan (v1.2.0) |
