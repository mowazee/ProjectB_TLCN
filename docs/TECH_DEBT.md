# Danh mục nợ kỹ thuật và kế hoạch xử lý

Cập nhật: 20/12/2026. Mỗi mục: vì sao là nợ, rủi ro, kế hoạch. Mức ưu tiên: **Cao** = ảnh hưởng nghiệm thu/vận hành,
**TB** = nên làm trong kỳ, **Thấp** = để học kỳ sau.

| # | Nợ kỹ thuật | Rủi ro | Kế hoạch xử lý | Ưu tiên |
|---|---|---|---|---|
| 1 | ~~Chưa có môi trường công khai và triển khai tự động~~ — **đã xử lý**: production trên VPS Google Cloud từ 04/12, VPS VNPT từ 26/12 (HTTPS), CD bằng tag (17 lần phát hành đến v1.0.1, tự rollback). Còn thiếu cảnh báo uptime | Sự cố chỉ phát hiện khi người dùng báo | Dịch vụ theo dõi ngoài (UptimeRobot/Healthchecks) gọi `/health`, gửi email | TB |
| 2 | Lịch beat lưu trong container (`/tmp/celerybeat-schedule`), khởi động lại thì bộ đếm chạy lại từ đầu | Tác vụ chu kỳ dài có thể không chạy (đã giảm chu kỳ dọn còn 1 giờ ở PR #45) | Lưu schedule vào volume hoặc dùng scheduler đọc mốc chạy cuối từ DB | TB |
| 3 | Job gửi email `EMAIL` dùng chung worker với OCR | OTP/link chia sẻ đến chậm khi đang OCR tài liệu dài | Tách hàng đợi `mail` + worker nhẹ | TB |
| 4 | `NEEDS_REVIEW_THRESHOLD`, ngưỡng "dòng tin cậy thấp" (0,8) trong OCR Editor đặt cố định | Gắn cờ cần xem lại chưa sát dữ liệu thật | Hiệu chỉnh bằng `eval/calibrate_threshold.py` trên ≥ 30 trang thật | TB |
| 5 | NFR-08 (độ chính xác OCR) mới đo trên tập nhỏ: 27 trang, trong đó 3 trang scan thật (98,8% / 98,2%, 20/12) | Số liệu chưa đủ tin cậy để công bố | Lập tập test ≥ 30 trang mỗi loại (scan rõ, scan khó, chữ viết tay) | Cao |
| 6 | Độ phủ test frontend 76% số dòng (backend 93%) | Lỗi giao diện ít được bắt tự động | Bổ sung test cho trang admin (Thống kê, Cấu hình), OCR Editor | TB |
| 7 | Hàng chờ duyệt không hiện vị trí bản cứng (module workflow không phụ thuộc borrowing) | Kiểm duyệt phải mở từng tài liệu để xem vị trí | Thêm API truy vấn công khai của borrowing cho workflow đọc (điểm mở rộng có sẵn) | Thấp |
| 8 | ~~Trang Hướng dẫn sử dụng (FR-21) đang trống~~ — **đã xử lý**: Admin tải tài liệu lên (#59), đã soạn `document/6 - Huong_dan_su_dung_he_thong.docx` | — | Cập nhật bản hướng dẫn khi giao diện đổi | Thấp |
| 9 | Kiểm thử tải chưa chạy trực tiếp trên VPS | Đã đo trên bản build production chạy Docker 20/12 (50 người: p95 1,40 s, đạt), nhưng API 1 tiến trình là điểm nghẽn (~50 yêu cầu/giây) | Chạy kịch bản tải trên VPS giờ thấp điểm; uvicorn nhiều worker | TB |
| 10 | Hỏi đáp tài liệu (P3-01, RAG) chưa làm | Ngoài phạm vi kỳ này | Học kỳ sau theo SDD mục 5 | Thấp |
| 11 | ~~2 lỗi kiểm thử hộp đen mở lại: BUG_QL_02, BUG_TK_01~~ — **đã xử lý** 21/12: form Sửa thông tin báo "Tiêu đề không được để trống", máy chủ dịch thông báo kiểm tra dữ liệu (Pydantic) sang tiếng Việt; khoảng ngày sai thì danh sách không gọi máy chủ và không hiện tài liệu nào | — | — | — |
| 12 | ~~E2E `test_import_auto_category_with_manifest` dùng locator "2/2 file đã nhập" khớp nhiều dòng khi Lô gần đây còn lô cũ~~ — **đã xử lý** 21/12: chờ sang trang Báo cáo lô rồi mới kiểm, tên danh mục tra theo mã; chạy trên bản Docker đã có dữ liệu 13 passed, 1 skipped | — | Khi viết E2E mới: không giả định CSDL sạch | Thấp |
| 13 | Ruleset `protect-main` chưa bật *Require status checks*; chưa có review PR chính thức | CI đỏ vẫn merge được bằng quyền Admin | Bật required checks (GUIDE 7.1), mỗi PR một thành viên khác approve | TB |
| 14 | `DATA_DICTIONARY.md` chỉ sinh lại bằng tay | Lệch model khi quên chạy (đã lệch 3 bảng từ migration 0122–0124, sửa 20/12; cột 0125 sinh lại 25/12) | Thêm bước CI chạy `gen_data_dictionary.py` và báo lệch | Thấp |
| 15 | pip-audit bỏ qua CVE-2026-137940 (Pillow ImageMath, chưa có bản sửa; hệ thống không dùng ImageMath), thêm 25/12 ở PR #84 | Bỏ sót nếu quên gỡ khi Pillow ra bản sửa | Theo dõi Pillow, nâng phiên bản trong `constraints.txt` rồi gỡ `--ignore-vuln` ở `backend.yml` | Thấp |
| 16 | Sửa lỗi chọn sai người nhận/sai quyền chỉ chặn dữ liệu mới, không dọn dữ liệu sai đã tạo (BUG-20: thông báo gửi nhầm còn sau v1.0.0, dọn ở migration 0126 - v1.0.1) | Lỗi "vẫn còn" trên production dù mã đã đúng, nhất là khi chuyển CSDL sang máy mới | Khi sửa lỗi có để lại dữ liệu sai: kèm migration dọn dữ liệu và test cho migration (CONTRIBUTING mục 2) | Thấp |
