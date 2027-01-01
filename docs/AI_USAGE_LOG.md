# Nhật ký sử dụng AI (AI Usage Log)

Kê khai theo rubric TC2.3. Nhóm **có sử dụng** công cụ AI. Nhật ký phải khớp với lịch sử Git và Pull Request: mỗi dòng
ghi PR tương ứng để hội đồng đối chiếu.

> AI** (Co-Authored-By / "Generated with Claude Code"). Việc dùng AI được kê khai đầy đủ tại đây thay cho các dòng đó.

## 1. Công cụ và cách dùng

| Công cụ | Phiên bản | Dùng cho | Không dùng cho |
|---|---|---|---|
| Claude Code (Anthropic), chạy trong VS Code | Claude Opus | Phân tích tác động yêu cầu; soạn đặc tả (SDD, file 2, file 3) theo quyết định của nhóm; sinh mã backend/frontend, migration, test; chạy test, lint, CI; vẽ sơ đồ (Graphviz); viết README/GUIDE/SUMMARY | Ra quyết định nghiệp vụ (nhóm chốt: D-11…D-16, KPI, phạm vi); merge PR (nhóm review và merge); dữ liệu thật của người dùng |
| _(nhóm điền thêm nếu có: ChatGPT, Gemini…)_ | | | |

## 2. Quy trình kiểm soát đầu ra AI

1. Nhóm nêu yêu cầu → AI **đánh giá tác động** và đề xuất phương án → **nhóm chốt quyết định** (ghi vào SDD mục 11).
2. AI cập nhật đặc tả trước (PR riêng), nhóm đọc và merge; sau đó AI hiện thực trên nhánh riêng.
3. Mỗi PR: AI chạy toàn bộ test (backend SQLite + mọi cờ P2, frontend), lint (ruff, mypy, import-linter, ESLint, tsc);
   CI chạy lại trên PostgreSQL + Redis thật và E2E. **Không merge khi CI chưa xanh.**
4. Nhóm review theo checklist [CONTRIBUTING.md](../CONTRIBUTING.md) mục 5 (đọc hiểu, đối chiếu tài liệu chính thức,
   giấy phép, dữ liệu nhạy cảm) rồi mới merge.
5. Lỗi của AI phát hiện được ghi vào mục 4 kèm nguyên nhân và nơi sửa.

## 3. Nhật ký theo PR

| PR | Ngày | Nội dung | Phần AI thực hiện | Phần nhóm thực hiện / quyết định |
|---|---|---|---|---|
| #1–#28 | 09/10–02/11 | MVP + P2, CI, giao diện, OCR tiếng Việt | _(nhóm điền: phần nào dùng AI, phần nào tự làm)_ | _(nhóm điền)_ |
| #29 | 10/11 | Đặc tả v0.13 (FR-14…FR-18, D-12, D-13), vẽ lại Hình 1, 2b, 8 | Đánh giá tác động 8 tính năng, soạn đặc tả, vẽ sơ đồ | Chốt: audit ≥ 180 ngày, manifest, Kho chung, thống kê chỉ Admin, link ≤ 24 giờ + OTP, Gmail SMTP |
| #30–#37 | 10/11 | Hiện thực FR-06, D-12, FR-14, FR-05, FR-16, FR-17, FR-15, FR-18 | Mã, migration 0111–0115, test, tài liệu | Review, thử trên Docker, merge |
| #38 | 10/11 | README, GUIDE, SUMMARY, script CSDL v0.13 | Soạn tài liệu, sinh script từ Alembic | Review |
| #39 | 11/11 | Đặc tả v0.14 (FR-19, FR-20, D-14, D-15) | Đánh giá tác động, soạn đặc tả, Hình 2c, 9 | Chốt: 23:59, ẩn mặc định, lý do bắt buộc, ≤ 20 tài liệu, nhắc trước hạn, lịch sử tài liệu không bị xóa |
| #40–#42 | 11/11 | D-15, FR-19 hiệu lực, FR-20 duyệt hàng loạt | Mã, migration 0116, test | Review, merge |
| #43 | 11/11 | Hàng đợi 30 ngày, xóa vĩnh viễn không giữ nhật ký, chỉ manifest, trang Hướng dẫn | Mã, test | Đề xuất 4 điều chỉnh sau khi chạy thử |
| #44 | 11/11 | Đặc tả v0.15; gộp nhiều file qua `file_name`, file mẫu ZIP | Đặc tả, mã, test | Yêu cầu tên file gộp theo `title`, hướng dẫn nằm trong file mẫu |
| #45, #46 | 11/11 | Beat dọn mỗi giờ, lọc nhật ký theo tên, cột Tên tài liệu | Tìm nguyên nhân, mã, test | Phát hiện lỗi khi dùng thử (thùng rác, ô lọc), chọn phương án cột riêng |
| #47–#58 | 28/11 | Cải tiến theo rubric: CI bảo mật, độ phủ, tài liệu kiểm thử/thiết kế, xử lý issue SonarCloud | Cấu hình CI, tài liệu, script | Chọn phạm vi, hoãn staging |
| #59 | 28/11 | Admin tải lên tài liệu Hướng dẫn sử dụng; sửa yêu cầu mượn bị treo khi tài liệu bị xóa | Tìm nguyên nhân lỗi treo, thiết kế module guides, mã, test, giao diện theo ảnh mẫu | Đưa ảnh mẫu giao diện, phát hiện lỗi khi dùng thử, nghiệm thu |
| #60 | 28/11 | Kiểm thử tải NFR-04 | Sửa script (cookie Secure), chạy 2 mức tải, ghi kết quả | Build lại hệ thống, xem số liệu |
| #61 | 28/11 | Đặc tả v0.16 (file 0, 2, 3, 4) | Đối chiếu code để ghi đúng thực tế, sửa docx giữ định dạng, vẽ Hình 2d và 8b, sinh script CSDL | Yêu cầu cập nhật, duyệt nội dung |
| #62 | 28/11 | Khóa tài khoản sau 5 lần sai, quên mật khẩu qua email, xác nhận mượn khi xóa tài liệu | Thiết kế, mã, migration 0119, test; tìm nguyên nhân lỗi 500 qua log container | Nêu yêu cầu, chốt câu thông báo và quy tắc (Admin khóa không tự mở), thử trên Docker |
| #63 | 04/12 | Triển khai production và CI/CD | Hướng dẫn từng bước lên VPS (docs/DEPLOY.md), workflow deploy, script deploy có tự rollback, chạy thử script với lệnh giả lập | Chuẩn bị VPS, tên miền, làm theo từng bước trên server, chọn phương án |
| #64 | 05/12 | Sửa lỗi OCR thất bại với PDF có ký tự NUL trong lớp chữ (lỗi trên production) | Đọc log worker trên VPS do người dùng gửi, tìm nguyên nhân, sửa, viết test tái hiện | Thử tài liệu thật trên production, gửi log, nghiệm thu |
| #65 | 05/12 | Cấu hình email trong Cấu hình hệ thống | Đánh giá rủi ro (mật khẩu trong CSDL, SSRF, chiếm tài khoản Admin), thiết kế mã hóa + xác nhận mật khẩu, mã, test, giao diện | Đề xuất ý tưởng, chốt yêu cầu nhập lại mật khẩu, nghiệm thu |
| #66 | 06/12 | Trang Tổng quan: đếm job theo job mới nhất, giải thích điểm tin cậy | Tìm nguyên nhân số job lỗi không khớp, sửa, test tái hiện, giải thích logic confidence | Phát hiện bất thường khi dùng production, nghiệm thu |
| #67 | 06/12 | Lọc thời gian trang Tổng quan, cấu hình lưu hàng đợi, ZIP có thư mục bọc ngoài, chặn xóa tài liệu đã xuất bản | Đánh giá tác động của việc dọn log lên số liệu, thiết kế, mã, test (ranh giới ngày giờ Việt Nam) | Đề xuất yêu cầu, chốt cách lọc theo ngày tải lên, phát hiện lỗi ZIP khi dùng thử |
| #68 | 08/12 | Sửa OCR lỗi với điểm NaN (tài liệu scan nhiều trang); Admin xóa vĩnh viễn ngay / dọn thùng rác; xóa nhật ký thùng rác | Chạy lại quy trình OCR trên file thật ở máy người dùng để tìm trang lỗi, sửa, test; thiết kế chức năng thùng rác | Phát hiện lỗi trên production, cung cấp file mẫu, chọn phạm vi chức năng thùng rác |
| #69 | 08/12 | Thùng rác: nhật ký tài liệu đã xóa vĩnh viễn, Xóa ngay, Dọn sạch, tự xóa nhật ký; tự xoay thẳng trang scan trước OCR | Thử model hướng trang trên dữ liệu tự tạo, đo trước/sau, thiết kế bảng trash_entries, sửa job treo chặn dọn thùng rác, test | Mô tả lại đúng ý chức năng thùng rác, yêu cầu tự xoay trang, nghiệm thu |
| #70 | 08/12 | Sửa lỗi "Xóa ngay"/"Dọn sạch thùng rác" trên production (trigger chỉ-thêm-mới của nhật ký chặn xóa); thứ tự xóa an toàn CSDL trước, file sau; script kiểm tra file thiếu; sửa build máy dev | Đọc log production tìm nguyên nhân, viết migration 0121, test trên PostgreSQL thật, rà soát thứ tự xóa, tìm nguyên nhân build lỗi (.env UTF-16, pip timeout) | Phát hiện lỗi trên production, cung cấp log VPS, yêu cầu rà soát kỹ |
| #71 | 08/12 | Nguồn dự phòng VietOCR khi vocr.vn lỗi chứng chỉ: cấu hình đóng gói, weights trên GitHub Release kiểm SHA-256 | Đọc log CI compose tìm nguyên nhân, thiết kế thứ tự nguồn, mã, test, chạy thử với cache trống | Yêu cầu vẫn ưu tiên vocr.vn để lấy bản mới, đồng ý đăng file model lên Release |
| #72 | 08/12 | Chỉ job OCR/trích xuất/phân loại được Chạy lại/Dừng; nhập hàng loạt xóa file tạm khi lô kết thúc (kể cả lỗi) và dọn định kỳ; hướng dẫn chuyển http sang https | Tìm nguyên nhân Chạy lại lô nhập nhập lại cả lô (file tạm không bị xóa khi lỗi), kiểm tra cổng 80 production, mã, test | Phát hiện lỗ hổng khi dùng thử, chốt phạm vi job được chạy lại/dừng, nghiệm thu |
| Đặc tả v0.21 | 08/12 | Đồng bộ đặc tả (file 0, 2, 3, 4) với PR #62–#72; README, SUMMARY, GUIDE; hướng dẫn sử dụng cho người dùng cuối (file 6) | Đối chiếu code (router, migration, nhãn giao diện) để ghi đúng thực tế, sửa docx giữ định dạng, vẽ Hình 2e và 8c, sinh script CSDL từ Alembic, soạn hướng dẫn theo vai trò | Chốt đánh số phiên bản đặc tả theo số phát hành (v0.21), duyệt nội dung |
| #74 | 17/12 | Kiểm thử production: rút lại chỉ khi Chờ duyệt, tab Chờ xuất bản, ẩn job quá hạn, mặc định hiện tài liệu hết hiệu lực | Mã, test, cập nhật đặc tả | Phát hiện khi dùng thử, chốt quy tắc, nghiệm thu |
| #75, #76 | 19/12 | Dùng thử vòng 1: form Duyệt có danh mục và mục kiểm tra, cảnh báo trùng, cảnh báo xác nhận trường, lý do từ chối, lịch sử phiếu mượn, trang không có quyền, ngày dd/mm/yyyy | Đánh giá tác động, mã, migration 0122–0123, test | Tổng hợp phản hồi người dùng thử và lỗi kiểm thử hộp đen, chốt câu chữ, nghiệm thu trên production |
| #77, #78 | 19/12 | Dùng thử vòng 2: tên hệ thống, tên thành viên ở đăng nhập, Lô gần đây, ô chọn ngày | Mã, test | Chốt tên hệ thống và cách ngắt dòng, nghiệm thu |
| #79 | 19/12 | Xóa thông báo của tài liệu đã xóa, tự dọn thông báo đã đọc, hiện phiên bản; đặc tả v0.25 bản chính thức; tách assert gộp (SonarQube) | Mã, migration 0124, test, đặc tả | Chốt thời hạn 90 ngày, duyệt đặc tả |
| #80 | 20/12 | Deploy dọn image phiên bản cũ trước khi pull (VPS hết đĩa khi triển khai v0.25.0) | Đọc log deploy, tìm nguyên nhân, sửa script | Gửi log, dọn đĩa trên VPS, phát hành lại v0.25.1 |
| (tài liệu) | 20–21/12 | Hồ sơ môn Kiểm thử phần mềm, báo cáo TLCN, đồng bộ tài liệu repo | Dựng bản build production, nạp dữ liệu qua API, đo OCR và tải, chụp màn hình, soạn bản thảo, sinh lại DATA_DICTIONARY | Thiết kế/chạy test case, đọc và sửa bản thảo, điền phần thông tin nhóm |
| #82 | 21/12 | Sửa BUG_TK_01, BUG_QL_02 (thông báo kiểm tra dữ liệu tiếng Việt); E2E không phụ thuộc dữ liệu có sẵn; tài liệu: SonarCloud xanh, số liệu CI và độ phủ | Tìm nguyên nhân, sửa mã, test, kiểm thử lại trên bản Docker | Đánh dấu 11 issue SonarCloud đã xem xét, yêu cầu sửa 2 lỗi mở lại, duyệt kết quả |
| #83 | 21/12 | Đồng bộ tài liệu đến v0.25.2 (phiên bản, số lần phát hành, lịch sử PR) | Rà và sửa tài liệu | Phát hành tag v0.25.2, duyệt |
| #84 | 25/12 | Sửa 68 lỗi kiểm thử hộp đen (TC_FAIL, TC_FAIL2): mượn/vị trí kho (migration 0125), xuất bản lại, tìm kiếm theo từ, không phân biệt dấu, bộ lọc trên URL, hộp thoại; Pillow 13; sửa E2E theo câu chữ mới | Đọc file lỗi, tìm nguyên nhân, sửa mã, migration, test; sửa CI đỏ (E2E, pip-audit) | Chạy test case, ghi lỗi vào TC_FAIL/TC_FAIL2, duyệt, phát hành tag v1.0.0 |
| #85 | 25/12 | Đồng bộ tài liệu đến v1.0.0 (số liệu, quy tắc BR-28…BR-30, từ điển dữ liệu, script CSDL thêm 0125) | Rà tài liệu, đo lại độ phủ và tỉ lệ CI xanh, chạy thử script CSDL trên PostgreSQL 18 | Duyệt |
| #86 | 26/12 | Đặc tả v1.0.0: SDD, Đặc tả đề tài, Use Case/Sequence/ERD, khảo sát, script CSDL; quyết định D-23, D-24 | Rà PR #80–#85 và OpenAPI, viết script sửa docx giữ định dạng, vẽ Hình 8e, xuất PDF kiểm tra trình bày | Duyệt nội dung đặc tả và quyết định D-23, D-24 |
| #87 | 26/12 | Sửa BUG-20 còn trên production (migration 0126 dọn thông báo gửi nhầm, test migration); đồng bộ README, SUMMARY, GUIDE, CONTRIBUTING, DEPLOY, TEST_PLAN, TECH_DEBT theo v1.0.1 và VPS VNPT | Tái hiện TC-97 trên mã hiện tại (không lỗi), xác định nguyên nhân là dữ liệu cũ, viết migration và test, chạy lint/test, cập nhật tài liệu | Phát hiện lỗi còn trên production sau khi chuyển VPS, duyệt, phát hành tag v1.0.1 để thử CI/CD trên VPS mới |
| #88 | 01/01 | v1.1.0: chặn xóa tài liệu chờ duyệt/chờ xuất bản, khôi phục về Nháp, trả lại từ Đã duyệt (migration 0127); chọn số dòng mỗi trang; nhật ký mặc định 30 ngày; bộ lọc mặc định Tất cả; danh sách tài liệu ở trang Thống kê | Đọc mã tìm nguyên nhân, đề xuất cách xử lý, viết mã và test, chạy thử trên PostgreSQL và trình duyệt, cập nhật tài liệu | Phát hiện lỗi và nêu yêu cầu khi kiểm thử thêm, chốt quy tắc (giữ bộ lọc khi Quay lại, Admin xóa được tài liệu đã hủy xuất bản), duyệt |
| #89 | 01/01 | v1.2.0: cảnh báo tài liệu sắp hết hiệu lực gửi cả Kiểm duyệt viên phòng ban, nhắc lại khi còn 1 ngày (migration 0128), nhãn, bộ lọc và thẻ ở Tổng quan | Kiểm tra chức năng hiện có, nêu điểm thiếu, viết mã và test, chạy thử trên PostgreSQL và trình duyệt, cập nhật tài liệu | Nêu yêu cầu cảnh báo trước 7 ngày, chọn làm cả ba đề xuất |

## 4. Lỗi / ảo giác của AI đã phát hiện và sửa

| # | Lỗi | Phát hiện bằng | Nguyên nhân | Sửa tại |
|---|---|---|---|---|
| 1 | Thêm bắt buộc chọn hiệu lực khi gửi duyệt nhưng **không cập nhật test E2E**, CI e2e đỏ (nút Xác nhận bị khóa) | CI e2e | AI chỉ chạy test backend/frontend ở máy, bỏ sót bộ E2E | PR #41 (commit sửa `submit_for_review`) |
| 2 | Lọc/tra tên tài liệu trong nhật ký **không khớp UUID trên SQLite** (cột khai báo không có kiểu) | Test mới thất bại | Dùng `table()` không gắn kiểu `Uuid`, SQLite lưu UUID dạng 32 ký tự hex | PR #46 |
| 3 | Migration 0112 khai báo cột `value` **cho phép NULL** trong khi model là NOT NULL | `alembic check` trên CI | Viết migration tay lệch với model | PR #32 |
| 4 | Test đọc lại dữ liệu sau tác vụ nền **thấy dữ liệu cũ** (tưởng câu lệnh xóa không chạy) | Test thất bại khi chạy bộ đầy đủ | Session SQLite của test giữ snapshot; phải `rollback()` trước khi đọc | PR #45 |
| 5 | Lệnh git trong một chuỗi lệnh **xóa nhầm script CSDL v0.13** khi bước trước lỗi | Kiểm tra `git status` | Ghép lệnh bằng `;` thay vì `&&`, bước sau vẫn chạy | PR #44 (khôi phục trước khi commit) |
| 6 | **Xóa nhánh khi PR #46 chưa merge xong**, GitHub tự đóng PR | Kiểm tra `main` sau khi xóa | Tin vào thông báo "đã merge" mà không kiểm tra trạng thái PR trước | Khôi phục nhánh, mở lại PR #46 |
| 7 | `ruff format` **định dạng lại cả file E2E** theo cấu hình sai thư mục | Xem `git diff` | Chạy formatter từ thư mục gốc không có cấu hình backend | Hoàn lại file trước khi commit (PR #43) |
| 8 | Test thứ tự nhật ký **chập chờn** trên PostgreSQL | CI | Không có `ORDER BY`, PostgreSQL không bảo đảm thứ tự | PR #31 (`order_by(AuditLog.id)`) |
| 9 | Tác vụ dọn thùng rác 24 giờ **không bao giờ chạy** khi hệ thống được build lại thường xuyên | Nhóm thấy tài liệu quá hạn vẫn còn | Beat lưu lịch trong container, khởi động lại thì bộ đếm chạy lại; AI không lường trước khi đặt chu kỳ | PR #45 (chu kỳ 1 giờ) |
| 10 | Graphviz **lỗi segfault** khi vẽ ERD | Chạy lệnh vẽ | Thẻ `<font>` rỗng trong nhãn HTML | PR #29 |
| 11 | Chức năng dọn thùng rác và tự xóa nhật ký **lỗi trên PostgreSQL** do trigger `audit_logs` chỉ cho thêm mới chặn DELETE; xóa file trước khi xóa CSDL nên lỗi giữa chừng để lại tài liệu mất file | Lỗi "Lỗi hệ thống" trên production | Chỉ chạy test trên SQLite (không có trigger), không đối chiếu migration 0001 | PR #70 (migration 0121, đổi thứ tự xóa, test PostgreSQL) |

## 5. Vấn đáp: các vị trí mã nên luyện giải thích

Chọn ngẫu nhiên để luyện (mỗi vị trí trả lời: làm gì, vì sao có, dữ liệu/thư viện từ đâu, bỏ đi thì sao):

- `backend/app/modules/documents/domain/policies.py` — quyền D-11 theo chủ sở hữu và trạng thái duyệt.
- `backend/app/modules/workflow/domain/state_machine.py` và `application/approvals.py` (`transition`, `bulk`).
- `backend/app/modules/documents/domain/validity.py` — quy tắc hết hiệu lực sau 23:59.
- `backend/app/modules/jobs/application/runner.py` — chạy job idempotent, retry.
- `backend/app/modules/ocr/` — pipeline OCR (PaddleOCR dò dòng, VietOCR đọc chữ, chống nghiêng).
- `backend/app/modules/sharing/application/links.py` — token băm, OTP, phiên xem riêng.
- `backend/app/modules/audit/application/retention.py` — phạm vi dọn nhật ký (D-15, D-16).
- `backend/app/modules/imports/domain/bundles.py` — phân tích manifest, gộp file.
- `frontend/src/features/workflow/ReviewsPage.tsx` — duyệt hàng loạt, checklist.
- `.github/workflows/*.yml` — các chặng CI và vì sao từng chặng chặn merge.
