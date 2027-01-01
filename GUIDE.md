# Hướng dẫn cài đặt, vận hành và phát triển (ProjectB)

## 1. Yêu cầu

| Thành phần | Phiên bản đã dùng | Ghi chú |
|---|---|---|
| Python | 3.12 | `backend/.venv` |
| Node.js | 24 (npm 11) | cài bằng `winget install OpenJS.NodeJS.LTS` (theo user) |
| PostgreSQL | 14+ (máy dev: 18) | demo tạo cluster riêng trong `.demo\`, không đụng service đã cài |
| Redis | 7+ (Docker: 8) | bắt buộc ở production (session + hàng đợi). Redis không có bản Windows chính thức → chạy trong Docker (mục 6); demo mục 3 dùng session bộ nhớ + broker PostgreSQL |
| Docker Desktop | Compose v2, WSL2 | chạy giống production (`docker-start.cmd`, mục 6); nên cấp ≥ 6 GB RAM (worker nạp cả OCR chữ in và chữ viết tay) |

## 2. Cài đặt lần đầu

```powershell
# Backend
cd D:\ProjectB_TLCN\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt -c constraints.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt -c constraints.txt   # PaddleOCR (worker OCR); scikit-learn (P2-05) đã có trong requirements.txt
# VietOCR - đọc đúng dấu tiếng Việt cho chữ in và chữ viết tay (mục 4.3, 9). Nên cài: không có thì chữ in lùi về
# PaddleOCR, bỏ mất chữ có dấu chồng ("Việt" -> "Vit")
.\.venv\Scripts\python.exe -m pip install -r requirements-hw.txt -c constraints.txt
.\.venv\Scripts\python.exe -m pip install vietocr==0.3.13 --no-deps
Copy-Item .env.example .env   # rồi sửa DATABASE_URL, REDIS_URL, mật khẩu

# Frontend
cd ..\frontend
npm ci
npm run gen:api               # sinh types từ docs/openapi.json
```

## 3. Demo một chạm (Windows)

```powershell
cd D:\ProjectB_TLCN
.\demo-start.cmd              # lần đầu: tạo DB demo, migrate, seed, worker, beat, API, build React
.\demo-start.cmd -Reset       # xóa sạch dữ liệu demo và tạo lại
.\demo-start.cmd -Mvp         # chỉ MVP (tắt mọi cờ P2)
.\demo-start.cmd -Rebuild     # build lại giao diện sau khi sửa frontend
.\demo-start.cmd -Port 8081   # đổi cổng giao diện (khi bản Docker đang giữ 8080)
.\demo-stop.cmd               # dừng tất cả (dữ liệu giữ trong .demo\)
```

PowerShell không chạy file ở thư mục hiện tại nếu thiếu `.\` — lỗi `demo-stop.cmd is not recognized` nghĩa là bạn quên `.\`.
Bấm đúp file `.cmd` trong Explorer cũng được.

- Giao diện: http://127.0.0.1:8080 · API docs: http://127.0.0.1:8000/docs
- Cổng: 8080 (React, `vite preview` + proxy `/api`), 8000 (FastAPI), 55434 (PostgreSQL demo, chỉ 127.0.0.1).
- Nhật ký: `.demo\logs\` (api, worker, beat, web, postgres).
- Giao diện sáng/tối: nút ở thanh tiêu đề (và góc trang đăng nhập), bấm để chuyển Theo hệ thống → Sáng → Tối.

| Vai trò | Đăng nhập | Mật khẩu |
|---|---|---|
| Quản trị viên | admin | Admin@12345 |
| Nghiệp vụ (P. Hành chính) | nhanvien | Demo@12345 |
| Kiểm duyệt (P. Hành chính) | kiemduyet | Demo@12345 |
| Nghiệp vụ (P. Kế toán) | ketoan | Demo@12345 |
| Người dùng thông thường (P. Hành chính) | nguoidung | Demo@12345 |

`nguoidung` chỉ xem, tìm kiếm, tải tài liệu **đã xuất bản** của phòng ban mình (SDD v0.7, FR-12): muốn thấy tài liệu,
đăng nhập `kiemduyet` duyệt và xuất bản trước. Ma trận quyền từng vai trò: Quản trị → Nhóm quyền.

Mỗi người dùng bấm vào avatar/tên ở góc phải thanh tiêu đề để mở **Tài khoản của tôi** (FR-09): sửa họ tên, số điện
thoại, đổi mật khẩu (đổi xong các thiết bị khác bị đăng xuất); chuông thông báo có "Xem tất cả thông báo". Admin quản lý
**Phòng ban** (FR-10, chỉ xóa được phòng ban không còn người dùng và tài liệu) và có nút "Đăng xuất khỏi mọi thiết bị"
trong form sửa người dùng. Đổi mật khẩu tài khoản demo xong muốn trả về mặc định: `.\demo-start.cmd -Reset`.

**Chia sẻ tài liệu** (FR-13, SDD v0.8): sau khi tài liệu được xuất bản, chủ sở hữu (hoặc Admin) bấm **Chia sẻ** ở trang chi
tiết và chọn: **Riêng tư** (chỉ mình, quản trị viên, kiểm duyệt viên của phòng và người được thêm), **Nội bộ** (mặc định:
phòng ban của tài liệu + các phòng ban tích chọn) hoặc **Toàn hệ thống**; có thể thêm từng người (gõ ≥ 2 ký tự để tìm,
người được thêm nhận thông báo). Người được chia sẻ chỉ xem, tìm kiếm, tải và yêu cầu mượn (Người dùng thông thường không
mượn); không sửa, xóa hay duyệt. Hủy xuất bản thì chia sẻ tạm ngưng, xuất bản lại thì áp dụng lại. Ở danh sách tài liệu,
nút **Được chia sẻ với tôi** lọc tài liệu người khác chia sẻ tới bạn: bạn được thêm đích danh (kể cả cùng phòng ban),
phòng ban của bạn được chọn ở chế độ Nội bộ, hoặc tài liệu Toàn hệ thống của phòng ban khác. Thử nhanh: `nhanvien` chia sẻ một tài liệu đã
xuất bản cho Phòng Kế toán → đăng nhập `ketoan` (tab ẩn danh) → Tài liệu → Được chia sẻ với tôi.

**Ai được sửa tài liệu** (D-11, SDD v0.12) — theo người tải lên và trạng thái duyệt:

| Trạng thái | Người tải lên | Kiểm duyệt viên phòng ban của tài liệu, Admin |
|---|---|---|
| Nháp / Bị từ chối (hoặc không bật `workflow`) | sửa, chạy lại OCR, gửi duyệt, xóa | chỉ xem |
| Chờ duyệt | chỉ xem; **Rút lại** để sửa | sửa (không chạy lại OCR); duyệt, từ chối |
| Đã duyệt (v0.21.3: không rút lại được) | chỉ xem | sửa (không chạy lại OCR); xuất bản ở **Duyệt tài liệu → Chờ xuất bản**; **Trả lại cho người tải lên** (v1.1.0) |
| Đã xuất bản | chỉ xem; chia sẻ | hủy xuất bản; chia sẻ |
| Đã hủy xuất bản | chỉ xem | sửa (không chạy lại OCR); xuất bản lại; **Trả lại cho người tải lên** (kèm ghi chú) |

Tài liệu được **Trả lại** sau hủy xuất bản về Nháp nhưng mang nhãn **"Trả lại – Hủy xuất bản"** (v0.22, ghi chú của Kiểm
duyệt viên ở tooltip và tab Lịch sử duyệt) để phân biệt với Nháp mới tải lên; trả lại từ Đã duyệt
(v1.1.0) mang nhãn **"Trả lại – Chưa xuất bản"**. Lọc cả hai ở Tài liệu → Trạng thái duyệt → "Bị trả lại". Nhãn tự mất
khi gửi duyệt lại.

**Lý do từ chối duyệt** (v0.23): tài liệu **Bị từ chối** hiện "Lý do: …" ngay dưới ô Trạng thái duyệt ở trang chi tiết
(tài liệu Trả lại hiện "Ghi chú trả lại: …"); gửi duyệt lại thì dòng này mất.

**Form Duyệt** (v0.22): ngoài hiệu lực và ghi chú, Kiểm duyệt viên xác nhận **Danh mục** (đổi được — lưu cùng lúc với
duyệt) và phải tích **"Kết quả OCR và trường trích xuất đã kiểm tra"**, **"Danh mục, tiêu đề, số hiệu đã đúng"** mới bấm
được Xác nhận.

"Sửa" gồm sửa thông tin/danh mục (kể cả áp dụng gợi ý), sửa nội dung OCR, trường trích xuất, vị trí lưu trữ. Đồng nghiệp
cùng phòng chỉ xem. Admin xóa được tài liệu của người khác (trừ Chờ duyệt, Đã duyệt, Đã xuất bản) và dừng được job kẹt, nhưng không chạy lại OCR tài liệu của người
khác; Khôi phục từ nhật ký (P2-09) không bị giới hạn. Trang chi tiết hiện lý do khi không sửa được (nút mờ + thông báo).
Thử nhanh: `nhanvien` gửi duyệt → `kiemduyet` đổi danh mục (được) nhưng Chạy lại OCR không có; xuất bản → không ai sửa;
hủy xuất bản → Trả lại → `nhanvien` sửa và gửi lại.

**Chọn danh mục khi tải lên** (D-10, SDD v0.9; cần cờ `classification`): mặc định **Danh mục gợi ý** — tài liệu tạm ở
danh mục hệ thống **"Chưa phân loại"**, OCR xong job phân loại tự áp dụng gợi ý cao nhất nếu đạt `CLASSIFY_MIN_SCORE`
(mặc định 0,3) và báo cho người tải lên; dưới ngưỡng thì giữ "Chưa phân loại" và báo để tự chọn (Sửa thông tin hoặc
Áp dụng một gợi ý). Chọn **Tôi chọn danh mục** để chọn ngay như trước. Tab **Gợi ý danh mục** ở trang chi tiết hiện
**Danh mục đang áp dụng** kèm nguồn (Người dùng chọn / Tự động phân loại / Chờ phân loại); bấm **Áp dụng** ở một gợi ý
thì khối này và danh sách cùng đổi, mỗi lúc chỉ một danh mục đang áp dụng. Mô hình chỉ học từ tài liệu có danh mục do
người dùng chọn/xác nhận; "Chưa phân loại" không ngừng dùng được, không chọn tay được và không bao giờ được gợi ý. Bật cờ
khi đã có một ít tài liệu được người dùng gán danh mục — chưa có dữ liệu mẫu, mô hình chỉ dựa vào tên/mô tả danh mục.

**Nhập hàng loạt** (`/imports`, P2-08; từ v0.15 chỉ theo `manifest.csv`): chọn **`manifest.csv` cùng các file**, hoặc
**một file ZIP có `manifest.csv` ở gốc**. Lô không có manifest bị từ chối (`MANIFEST_REQUIRED`). Danh mục chọn cho **cả
lô** giống khi tải lên: **Danh mục gợi ý** (mặc định khi bật `classification`, mỗi file tự phân loại sau OCR) hoặc một
danh mục cụ thể. Nút **Tải file mẫu** tải về `mau-nhap-hang-loat.zip` gồm `manifest.csv` mẫu (mã danh mục thật) và
`HUONG-DAN.txt` (cách điền từng cột) — trang web chỉ hiện một dòng nhắc để đỡ rối. Mỗi dòng là **một tài liệu**:

```
file_name,attachments,title,category,document_code,validity,valid_until
quyet-dinh-12.pdf,phu-luc-1.docx;bang-ke.xlsx,Quyết định số 12/2026,HOP-DONG,12/QĐ-UBND,effective,
trang-1.jpg;trang-2.jpg;trang-3.jpg,,Biên bản nghiệm thu,,05/BB,effective_until,31/12/2027
scan-001.pdf,,,,,,
```

| Cột | Ý nghĩa |
|---|---|
| `file_name` | **Bắt buộc** — file chính (được OCR), khớp tên file không phân biệt hoa/thường (trong ZIP chỉ cần đúng tên, không cần đường dẫn). Ghi **nhiều ảnh/PDF phân cách bằng `;`** thì gộp thành **một PDF** theo đúng thứ tự đã ghi (FR-16, tối đa `MAX_MERGE_FILES`); thiếu một file trong danh sách thì cả dòng lỗi `FILE_NOT_FOUND` |
| `attachments` | Tài liệu đi kèm (FR-15, không OCR), nhiều file ngăn cách bằng `;` |
| `title` | Tiêu đề; khi gộp nhiều file, **tên file PDF sau khi gộp** cũng lấy theo `title` (ký tự không hợp lệ trong tên file được thay bằng khoảng trắng). Trống thì lấy tên file đầu tiên trong `file_name` |
| `category` | **Mã** danh mục (Quản trị → Danh mục), ưu tiên hơn lựa chọn của cả lô |
| `document_code` | Số hiệu |
| `validity`, `valid_until` | Hiệu lực (FR-19): `effective`, `effective_until` (kèm ngày `31/12/2027` hoặc `2027-12-31`), `expired`, `unspecified`; trống = Không quy định |

Lưu CSV dạng UTF-8 (Excel: *CSV UTF-8*). File có trong lô mà không khai báo bị **bỏ qua** (báo cáo ghi
`NOT_IN_MANIFEST`); file khai báo mà không có trong lô, mã danh mục sai/ngừng dùng, hiệu lực sai chỉ làm lỗi dòng đó.
Báo cáo lô có cột **Danh mục** (kèm nguồn Người dùng chọn / Tự động / Chờ phân loại) và số tài liệu đi kèm. Lô không gửi
thông báo phân loại cho từng tài liệu, chỉ một thông báo "Nhập hàng loạt xong". Từ v0.15 **không còn** cách đặt tên thư
mục (`main.*`, `dinh-kem/`) và `metadata.csv`.

### Chức năng bổ sung v0.13 (SDD v0.13, sau buổi demo 09/11/2026)

**Tìm kiếm theo nội dung khớp cả tên tài liệu** (FR-06): gõ từ khóa ở **Tìm kiếm**, tài liệu có *tên* chứa từ khóa
(không phân biệt hoa thường, có dấu hay không) cũng hiện ra, kèm nhãn **Khớp tên tài liệu** (không có đoạn trích).
Tài liệu khớp cả tên lẫn nội dung xếp đầu.

**Bản cứng và Kho chung** (D-12, cần cờ `workflow` + `borrowing`): bấm **Gửi duyệt** sẽ hỏi *"Tài liệu có bản cứng
không?"* — **Có**: chọn kho/kệ (bắt buộc); **Không**: tài liệu vào **Kho chung (không có bản cứng)**. Chỉ mượn được tài
liệu **đã xuất bản** có bản cứng ở kho/kệ thật (bản nháp và tài liệu ở Kho chung không hiện form mượn). Sau khi xuất
bản, chỉ Kiểm duyệt viên phòng ban và Admin đổi được vị trí ở tab **Mượn hồ sơ** (v0.22: người tải lên chỉ xem); chọn
kho/kệ mới rồi bấm **Xác nhận vị trí lưu kho mới** mới lưu (Hủy để giữ vị trí cũ). Kho chung là vị trí hệ
thống (nhãn "Hệ thống" ở Quản trị → Kho lưu trữ), không sửa được.
**Từ chối cho mượn** (v0.22): Kiểm duyệt viên phải nhập lý do; lý do hiện trong danh sách yêu cầu mượn và thông báo
gửi người mượn. Cột Trạng thái của phiếu mượn (v0.23) ghi lịch sử xử lý: "Gửi yêu cầu · giờ ngày", "Duyệt bởi … ·
giờ ngày" / "Từ chối bởi … · giờ ngày" (kèm lý do), "Đã trả · xác nhận bởi … · giờ ngày". Phiếu trước v0.23 lấy lại
thời điểm từ nhật ký (migration 0123); nhật ký đã bị dọn thì chỉ hiện tên người duyệt.

**Cảnh báo tài liệu trùng** (v0.23): bấm **Tải lên** thì hệ thống kiểm tra tài liệu đã có **trùng nội dung file**
(mã SHA-256, tính trên trình duyệt; chỉ khi tải một file — trang http không tính được thì chỉ so tiêu đề) hoặc **trùng
tiêu đề** (không phân biệt hoa thường, khoảng trắng). Có trùng thì hiện danh sách kèm link; **Vẫn tải lên** để tiếp tục,
**Hủy** để xem lại — chỉ cảnh báo, không chặn. Chỉ so trong phạm vi tài liệu người dùng xem được, bỏ qua thùng rác.
Nhập hàng loạt vẫn nhập file trùng nhưng báo cáo lô ghi "Có thể trùng" kèm tài liệu đã có. File tải lên trước v0.23
được tính mã băm dần bởi tác vụ nền `backfill_file_hashes` (10 phút một lượt, 50 tài liệu).

**Xác nhận trường trích xuất** (v0.23): bấm Xác nhận khi trường **để trống**, hoặc giá trị **khác kết quả trích xuất tự
động** (hiện giá trị gốc), phải bấm **Vẫn xác nhận** mới lưu.

**Trang không có hoặc không có quyền truy cập** (v0.23): mở đường dẫn sai, trang của vai trò khác (vd. Duyệt tài liệu
khi là Nhân viên), tài liệu đã xóa hẳn / không có quyền xem, hay tính năng chưa bật đều hiện một trang chung kèm nút
**Về trang chủ** (không phân biệt "không tồn tại" và "không có quyền" để không lộ tài liệu). Máy chủ vẫn kiểm quyền.

**Tiêu đề tài liệu** (v0.23): tối đa 255 ký tự (ô nhập có bộ đếm). Khi tải lên, nhập hàng loạt hay sửa thông tin, hệ
thống bỏ khoảng trắng đầu/cuối và gộp nhiều khoảng trắng liên tiếp thành một trước khi lưu (tiêu đề cũ được chuẩn hóa
khi nâng cấp - migration 0123); tiêu đề chỉ có khoảng trắng bị từ chối. Ở mọi nơi hiển thị tên tài liệu ngoài trang chi
tiết (Tài liệu, Duyệt tài liệu, Tìm kiếm, Mượn hồ sơ, Thùng rác, Hàng đợi, Nhật ký, báo cáo lô, cảnh báo, tiêu đề hộp
thoại) tên rút gọn **tối đa 2 dòng, mỗi dòng tối đa 50 ký tự** (ngắt theo từ, dư thì "…"), rê chuột để xem đầy đủ; trang
chi tiết hiện đủ và tự xuống dòng kể cả chuỗi liền không dấu cách.

**Thông báo của tài liệu đã xóa** (v0.25): khi tài liệu bị xóa (vào thùng rác), mọi thông báo gắn với tài liệu đó
(gửi duyệt, duyệt/trả lại, chia sẻ, hiệu lực, phân loại, yêu cầu mượn...) bị xóa khỏi chuông và trang Thông báo của mọi
người; khôi phục tài liệu không đưa thông báo cũ trở lại. Thông báo về chính việc xóa (yêu cầu mượn bị từ chối vì tài
liệu đã bị xóa) vẫn giữ để người mượn biết. **Thông báo đã đọc** tạo cách đây quá số ngày cấu hình (mặc định 90,
Admin đổi 7–365 ở **Quản trị → Cấu hình**, `NOTIFICATION_RETENTION_DAYS`) được beat tự xóa; thông báo chưa đọc được giữ
đến khi người nhận đọc.

**Phiên bản hệ thống** (v0.25): màn hình đăng nhập và cuối thanh bên hiện "Phiên bản hiện tại: X.Y.Z". Bản phát hành lấy
từ tag (`release.yml` truyền `APP_VERSION=vX.Y.Z` khi build image web, bỏ chữ "v"); chạy cục bộ lấy `version` trong
`frontend/package.json`.

**Ô chọn ngày** (v0.24): mọi ô chọn ngày (lọc ở Tổng quan, Tài liệu, Thống kê, Nhật ký; mượn hồ sơ; hiệu lực) hiện và
gõ theo **dd/mm/yyyy** ở mọi trình duyệt (tự chèn dấu "/" khi gõ số), nút lịch bên phải mở bộ chọn ngày; gõ dở hoặc ngày
không có thật (vd. 31/02) thì rời ô sẽ trả lại giá trị cũ.

**Lô gần đây** (v0.24, trang Nhập hàng loạt): 5 lô mới nhất lấy từ máy chủ (thời điểm tải lên, trạng thái, số file đã
nhập) - xem được trên mọi máy; lô quá hạn lưu job không còn hiện.

**Ngày giờ** (v0.23): giao diện hiển thị ngày dạng **dd/mm/yyyy** và thời điểm dạng **HH:mm dd/mm/yyyy** theo giờ máy
người dùng. Email gửi đi (link chia sẻ ra ngoài, cảnh báo đổi cấu hình email) ghi giờ theo `APP_TIMEZONE` (mặc định
Asia/Ho_Chi_Minh) thay vì UTC. Máy chủ/VPS giữ giờ UTC, không cần đổi múi giờ hệ điều hành: dữ liệu lưu UTC, chỉ đổi
sang giờ Việt Nam khi hiển thị.

**Lọc theo thời gian ở trang Tài liệu** (v0.22): bộ lọc Tất cả / Theo tháng / Theo năm / Từ ngày – đến ngày (theo ngày
tải lên), **mặc định Tất cả** (v1.1.0; trước đó là năm hiện tại). Bấm thẻ ở Tổng quan sẽ mở danh sách với cùng khoảng thời gian đang chọn ở Tổng quan
để số liệu khớp. Ngày ngoài khoảng năm 2000 đến nay (vd. năm 0026 khi
đang gõ dở) hoặc ngày bắt đầu sau ngày kết thúc: hiện cảnh báo và không lọc (v0.23; máy chủ cũng trả 422).

**Tài liệu bị xóa khi đang có yêu cầu mượn** (P2-07): yêu cầu **đang chờ duyệt** tự chuyển **Đã từ chối** (nhật ký
`borrow_auto_reject`, lý do "Tài liệu đã bị xóa"), người mượn nhận thông báo. Yêu cầu **đã duyệt** (đang giữ bản cứng)
vẫn hiện ở trang Yêu cầu mượn của Kiểm duyệt viên để bấm **Ghi nhận trả**.

**Cấu hình thời gian lưu trữ** (FR-14, Admin): **Quản trị → Cấu hình** — số ngày giữ tài liệu trong thùng rác (1–365)
, số ngày lưu audit log (tối thiểu 180, tối đa 3650), hàng đợi xử lý (7–365), nhật ký tài liệu đã xóa vĩnh viễn
(1–3650) và thông báo đã đọc (7–365, mặc định 90 - v0.25). Beat xóa dữ liệu quá hạn ở lượt chạy kế tiếp; mỗi lần đổi và
mỗi lượt dọn audit đều ghi nhật ký. Thống kê (FR-17) không bị mất khi audit cũ bị xóa.

**OCR Editor** (FR-05 mức 1): đặt con trỏ vào một dòng chữ → khung dòng đó sáng lên trên ảnh (dòng đã sửa khác bản
OCR thì không tô); phóng to ảnh 100–300%; **Tới dòng tin cậy thấp kế tiếp**; **Tìm / Thay / Thay tất cả**; **Hoàn tác /
Làm lại**; phím tắt **Ctrl+S** lưu, **Ctrl+Z / Ctrl+Y**, **Ctrl+F**; nút **Trang trước / Trang sau**; **Xem khác biệt
với bản OCR**. Nháp tự lưu trong trình duyệt (không tạo phiên bản) — mở lại trang sẽ hỏi có khôi phục không.

**Tải lên nhiều file gộp thành một tài liệu** (FR-16): ở **Tải lên** chọn nhiều ảnh/PDF (tối đa `MAX_MERGE_FILES`,
mặc định 20), sắp thứ tự bằng nút lên/xuống → hệ thống gộp thành một PDF (ảnh chuẩn về khổ A4) và OCR một lần. Một
file lỗi thì cả lượt bị từ chối, thông báo ghi rõ tên file. Tích **Giữ các file gốc riêng lẻ làm tài liệu đi kèm** nếu
muốn giữ bản gốc.

**Tài liệu đi kèm** (FR-15): tài liệu chính (OCR) kèm thêm file khác không OCR — Word, Excel, PowerPoint, ODT/ODS, PDF,
ảnh, TXT/CSV (không nhận file thực thi, file nén). Thêm khi tải lên (ô **Tài liệu đi kèm**) hoặc ở tab **Tài liệu đi
kèm** trên trang chi tiết. Ai xem được tài liệu thì tải được; thêm/xóa theo quyền sửa (D-11 — tài liệu đã xuất bản phải
hủy xuất bản/rút lại trước). **Tải cả bộ** tạo file .zip gồm file gốc và thư mục `di-kem/`. Giới hạn: 20 file/bộ, 25
MB/file, tổng 200 MB (`MAX_ATTACHMENTS`, `MAX_ATTACHMENT_MB`, `MAX_BUNDLE_MB`).

**Nhập hàng loạt theo bộ hồ sơ** (FR-15 + P2-08): khai báo tài liệu đi kèm ở cột `attachments` của `manifest.csv`
(xem **Nhập hàng loạt** ở trên). Cách đặt tên thư mục của v0.13 đã bỏ ở v0.15.

**Thống kê hoạt động** (FR-17, Admin): **Quản trị → Thống kê** — lọc khoảng thời gian (tối đa 366 ngày), gom theo
ngày/tuần/tháng, phòng ban, người dùng; thẻ số liệu tổng, biểu đồ xu hướng, biểu đồ so sánh phòng ban/người dùng, bảng
chi tiết, **Xuất CSV** (mở được bằng Excel). Số liệu tổng hợp theo ngày vào bảng `daily_activity_stats` (beat chạy mỗi
giờ, lần đầu tính bù 90 ngày); hôm nay tính trực tiếp. Cuối trang có **Danh sách tài liệu** (v1.1.0) theo cùng bộ lọc
thời gian, phòng ban, người tải lên; bấm tên để mở tài liệu, **Xuất danh sách** ra CSV.

**Chia sẻ ra ngoài bằng link + OTP** (FR-18, D-13; cần cấu hình SMTP — mục 4.4): trên tài liệu **đã xuất bản**, người
tải lên, Kiểm duyệt viên phòng ban hoặc Admin bấm **Chia sẻ ra ngoài** → nhập email người nhận, thời hạn (tối đa 24
giờ), có cho tải không → hệ thống gửi link `/s/…` qua email. Người nhận mở link, bấm **Gửi mã xác thực**, nhập mã 6 số
trong email (hiệu lực 10 phút; sai 5 lần khóa 15 phút) rồi xem trang, tải file gốc/tài liệu đi kèm/cả bộ nếu được
phép. Link mất hiệu lực khi hết hạn, bị thu hồi (nút **Thu hồi** trong hộp thoại) hoặc tài liệu bị hủy xuất bản, rút
lại, xóa. Mọi lượt tạo, xác thực, xem, tải ghi nhật ký.

Menu bên trái gom theo nhóm **Tài liệu / Quy trình / Quản trị / Cá nhân** (chỉ hiện mục vai trò đó dùng được).
**Hàng đợi xử lý** (`/jobs`, Nghiệp vụ và Admin, FR-11) liệt kê job OCR, trích xuất, phân loại, nhập hàng loạt, gửi email (`EMAIL`, v0.13); job OCR,
trích xuất, phân loại lỗi có nút "Chạy lại" (từ v0.21 các loại khác không chạy lại/dừng được). Job của tài liệu trong thùng rác không hiện (không chạy lại được); khôi phục tài liệu thì job hiện
lại. Nhãn **"Chờ quá lâu"** nghĩa là job đang chờ quá `JOB_REQUEUE_AFTER_SECONDS` (mặc định 10 phút) hoặc
đã bị beat gửi lại mà vẫn chưa chạy — thường do worker chưa bật hoặc không nghe hàng đợi đó (worker phải nghe
`-Q default,ocr,ocr_hw`, GUIDE 4.3). Danh sách tài liệu có cột và bộ lọc **trạng thái duyệt** khi bật cờ `workflow`; trang chi tiết
có nút **Quay lại** giữ nguyên bộ lọc đang dùng.

Gợi ý kịch bản demo: đăng nhập `nhanvien` → Tài liệu → mở hợp đồng mẫu → xem trang/sửa OCR (thử mở 2 tab để thấy 409) →
Tìm kiếm "nghiem thu" → mở kết quả (khung highlight) → gửi duyệt → đăng nhập `kiemduyet` (tab ẩn danh) → Duyệt tài liệu →
xuất bản; Mượn hồ sơ; Nhập hàng loạt (ZIP); `admin` → Nhật ký → Khôi phục.
Bổ sung v0.13: gửi duyệt khai báo bản cứng; tab Tài liệu đi kèm + Tải cả bộ; tải lên gộp nhiều ảnh; `admin` → Thống
kê, Cấu hình; Chia sẻ ra ngoài (cần SMTP hoặc Mailpit, mục 4.4).
Bổ sung v0.14–v0.15: gửi duyệt chọn hiệu lực; `kiemduyet` → Duyệt tài liệu → tích chọn vài tài liệu → **Duyệt và xuất
bản** (tích đủ checklist); Đổi hiệu lực một tài liệu đã xuất bản (nhập lý do); Nhập hàng loạt với `manifest.csv`.

### Chức năng v0.14–v0.16 (SDD v0.16)

**Hiệu lực tài liệu** (FR-19, D-14): bốn trạng thái **Còn hiệu lực**, **Còn hiệu lực đến ngày…**, **Hết hiệu lực**,
**Không quy định** (mặc định, kể cả tài liệu cũ).
- Bấm **Gửi duyệt** phải chọn hiệu lực (cùng hộp thoại bản cứng); "đến ngày" chỉ chọn được từ hôm nay. Gửi lại sau khi
  bị từ chối thì giữ lựa chọn cũ.
- Kiểm duyệt viên thấy hiệu lực người gửi đã khai trong hộp thoại **Duyệt** và sửa được.
- Nút **Đổi hiệu lực** trên trang chi tiết: người tải lên khi Nháp / Bị từ chối; Kiểm duyệt viên phòng ban và Admin mọi
  trạng thái — tài liệu đã duyệt/xuất bản **bắt buộc nhập lý do** (5–500 ký tự), kể cả gia hạn tài liệu đã hết hiệu lực.
- "Đến ngày D" còn hiệu lực trọn ngày D, **hết hiệu lực sau 23:59** (giờ `APP_TIMEZONE`). Hệ thống hiển thị đúng ngay,
  beat chạy mỗi giờ (`VALIDITY_CHECK_INTERVAL_SECONDS`) để chuyển trạng thái, ghi nhật ký và báo người tải lên.
- **Sắp hết hiệu lực** (v1.2.0): người tải lên **và Kiểm duyệt viên cùng phòng ban** với tài liệu được nhắc **hai lần**,
  khi còn ≤ 7 ngày (`VALIDITY_REMIND_DAYS`) và khi còn 1 ngày: thông báo trong hệ thống và email nếu đã cấu hình SMTP.
  Phòng ban không có Kiểm duyệt viên (hoặc tài liệu không thuộc phòng ban nào) thì báo Admin. Đặt ngày hết hạn đã sát
  (còn ≤ 1 ngày) thì chỉ nhắc một lần; đổi ngày hết hạn thì nhắc lại theo ngày mới.
- Trong thời gian đó tài liệu mang nhãn vàng **"Sắp hết hiệu lực (còn N ngày)"** ở Tài liệu, Tìm kiếm, Duyệt tài liệu và
  trang chi tiết (rê chuột để xem ngày); Tài liệu → Hiệu lực → **"Sắp hết hiệu lực"** để lọc; Tổng quan có thẻ **"Tài
  liệu sắp hết hiệu lực"** đếm các tài liệu bạn xem được, không theo khoảng thời gian đang chọn.
- Tài liệu hết hiệu lực **hiện mặc định** (v0.21.3) ở Tài liệu, Tìm kiếm, Duyệt tài liệu, và được tính ở Tổng quan
  nên số liệu khớp nhau; bỏ tích **Hiện tài liệu hết hiệu lực** để ẩn. Danh sách có bộ lọc Hiệu lực. Vẫn xem, mượn, chia
  sẻ được; trang chia sẻ ra ngoài và email chia sẻ ghi hiệu lực. Tài liệu đã xóa (thùng rác) không được tính.

**Chờ xuất bản** (v0.21.3): trang **Duyệt tài liệu** có hai tab — **Chờ duyệt** và **Chờ xuất bản** (tài liệu Đã duyệt
nhưng chưa xuất bản, xếp theo lúc duyệt, có người duyệt). Tick chọn → **Xuất bản**. Tổng quan có thẻ "Tài liệu chờ xuất
bản" (Kiểm duyệt viên, Admin).

**Cảnh báo trang cần xem lại** (v0.21.3): khi **Gửi duyệt**, **Duyệt** hoặc **Xuất bản** tài liệu có trang OCR "Cần xem
lại", hộp thoại hiện cảnh báo (số trang) cùng các mục hiệu lực/bản cứng; phải tích "Tôi đã biết, vẫn …" mới bấm được
**Xác nhận**, hoặc **Đóng** để hủy. Duyệt/xuất bản hàng loạt liệt kê các tài liệu có trang cần xem lại; hàng chờ hiện
nhãn "N trang cần xem lại" cạnh tiêu đề. Chỉ là cảnh báo, server không chặn.

**Duyệt, xuất bản, từ chối hàng loạt** (FR-20, Kiểm duyệt viên và Admin): ở **Duyệt tài liệu** tích chọn tối đa 20 tài
liệu (`BULK_REVIEW_MAX`) → **Duyệt**, **Duyệt và xuất bản** hoặc **Từ chối**. Duyệt phải tích đủ 4 mục (hiệu lực, vị trí
bản cứng, OCR/trích xuất, danh mục và thông tin); từ chối nhập một lý do chung; **Kiểm tra lại** đóng hộp thoại và giữ
lựa chọn. Mỗi tài liệu xử lý như duyệt lẻ: tài liệu lỗi (sai trạng thái, khác phòng ban) không ảnh hưởng tài liệu khác;
bảng kết quả ghi số thành công, lỗi và lý do. Vị trí bản cứng xem ở trang chi tiết từng tài liệu.

**Dữ liệu được giữ bao lâu** (D-15, D-16):

| Dữ liệu | Giữ | Ghi chú |
|---|---|---|
| Tài liệu trong thùng rác | theo Quản trị → Cấu hình (1–365 ngày, mặc định 30) | quá hạn: **xóa vĩnh viễn** mọi file (gốc, ảnh trang, đi kèm), dữ liệu và **toàn bộ nhật ký** của tài liệu; lượt xóa không ghi nhật ký |
| Lịch sử thay đổi của tài liệu còn tồn tại | vĩnh viễn | sửa, OCR, duyệt, xuất bản, hiệu lực, vị trí, chia sẻ… |
| Nhật ký vận hành | theo Cấu hình (180–3650 ngày) | đăng nhập, quản trị, lượt tải, xem/tải qua link ngoài |
| Hàng đợi xử lý (job đã xong/lỗi) | theo Quản trị → Cấu hình (7–365 ngày, mặc định 30, v0.19) | giữ job mới nhất của mỗi tài liệu (trang chi tiết cần) nhưng **ẩn khỏi Hàng đợi xử lý** khi quá hạn (v0.21.3); báo cáo lô nhập hàng loạt quá hạn không còn xem được |

**Thùng rác (v0.21):** gồm 2 phần. *Chờ khôi phục*: tài liệu còn hạn, người tải lên / Admin bấm **Khôi phục**; Admin
có nút **Xóa ngay** để xóa vĩnh viễn trước hạn. *Nhật ký tài liệu đã xóa vĩnh viễn*: tài liệu hết hạn bị hệ thống xóa
(trạng thái *Đã quá hạn khôi phục*) hoặc bị Admin Xóa ngay (*Đã xóa vĩnh viễn trước hạn khôi phục*), chỉ còn dòng
nhật ký, không khôi phục được. Các dòng này tự xóa sau **Quản trị → Cấu hình → Lưu nhật ký tài liệu đã xóa vĩnh viễn**
(1–3650 ngày, mặc định 30). Admin **Dọn sạch thùng rác** xóa ngay mọi dòng nhật ký và tài liệu đã quá hạn còn sót; tài
liệu còn hạn khôi phục được giữ nguyên. Job treo quá `JOB_STALE_SECONDS` (worker chết giữa chừng) không còn chặn việc
xóa tài liệu quá hạn.

Beat chạy các tác vụ dọn (thùng rác, audit, hàng đợi) **mỗi giờ** (`PURGE_INTERVAL_SECONDS=3600`). Trước đây chu kỳ là
24 giờ, mà beat lưu lịch trong container nên mỗi lần build lại/khởi động lại bộ đếm chạy lại từ đầu; vì vậy tài liệu
quá hạn có thể nằm mãi trong thùng rác. Lượt dọn cũng xóa nhật ký còn sót của tài liệu đã xóa vĩnh viễn trước v0.15.

**Nhật ký hệ thống** (Quản trị → Nhật ký): lọc theo khoảng ngày, **hành động** (gõ một phần, vd. `share`, `upload`,
`ocr`), **người dùng** (tên đăng nhập hoặc họ tên) và **tài liệu** (tên tài liệu) — không cần biết ID. Mở từ trang
Người dùng/Nhóm quyền thì trang tự lọc theo người đó, có nút **Bỏ lọc**. Cột **Tên tài liệu** hiện tên (bấm để mở tài liệu); dòng không gắn tài liệu hoặc tài liệu đã xóa hiện "—".

**Hướng dẫn sử dụng** (FR-21): menu **Hướng dẫn sử dụng** (`/guide`). Mọi người dùng đã đăng nhập thấy bảng tài liệu
hướng dẫn (Tiêu đề / Người đăng / Thời gian đăng, mới nhất trước), gõ ô tìm kiếm để lọc theo tiêu đề hoặc mô tả. Bấm
tiêu đề: PDF, ảnh, video MP4 mở ở tab mới; Word/Excel/PowerPoint tải về. **Admin** có nút **Tải lên tài liệu** (file
PDF, DOCX, XLSX, PPTX, PNG, JPG, MP4; tối đa `MAX_GUIDE_MB`, mặc định 100 MB; tiêu đề để trống thì lấy tên file) và
nút **Sửa** (tiêu đề, mô tả) / **Xóa** (xóa luôn file trong kho) ở từng dòng. File được kiểm tra đúng định dạng theo
nội dung (đổi đuôi `.exe` thành `.pdf` bị từ chối); mỗi lần tải lên, sửa, xóa đều ghi nhật ký (module `guides`).
Bản hướng dẫn cho người dùng cuối (Nhân viên nghiệp vụ, Kiểm duyệt viên, Người dùng thông thường) soạn sẵn ở
`document/6 - Huong_dan_su_dung_he_thong.docx` — Admin tải file này lên trang Hướng dẫn sử dụng.

### Chức năng v0.17–v0.21 (SDD v0.21)

**Đăng nhập, quên mật khẩu** (FR-01, D-18): nhập sai mật khẩu **5 lần liên tiếp** (`ACCOUNT_LOCK_THRESHOLD`) thì tài
khoản bị khóa, màn hình báo "Tài khoản đã bị khóa, vui lòng liên hệ Quản trị viên"; đăng nhập đúng thì bộ đếm về 0.
Thông báo sai mật khẩu giống nhau cho mọi trường hợp (không lộ tài khoản có tồn tại). Khi đã cấu hình email, trang đăng
nhập có liên kết **Quên mật khẩu?** → nhập tên đăng nhập hoặc email → hệ thống gửi link `/reset-password/…` (hiệu lực
30 phút, dùng một lần, tối đa 3 thư mỗi giờ) → đặt mật khẩu mới (≥ 8 ký tự): mọi phiên cũ bị đăng xuất, tài khoản khóa
do nhập sai được mở lại. Tài khoản do Admin khóa thì không mở được bằng email (báo liên hệ Quản trị viên). Admin vẫn mở
khóa / đặt lại mật khẩu ở **Quản trị → Người dùng**.

**Xóa tài liệu** (FR-07, D-19): tài liệu đang được mượn bản cứng hoặc có yêu cầu mượn chờ duyệt → hộp thoại nêu số yêu
cầu; bấm xác nhận thì yêu cầu đang mượn được ghi nhận trả, yêu cầu chờ bị từ chối rồi mới xóa. Tài liệu **Đã xuất bản**
không xóa được, kể cả Admin — Hủy xuất bản trước. Tài liệu **Chờ duyệt** / **Đã duyệt** cũng vậy (v1.1.0, BR-31) — Rút
lại, Từ chối hoặc Trả lại trước. Khôi phục từ thùng rác luôn đưa tài liệu về **Nháp**, phải gửi duyệt lại.

**Trang Tổng quan** (FR-08): ô **Xem theo** (Tất cả / Theo tháng / Theo năm / Từ ngày – đến ngày) lọc số liệu theo
ngày tải lên của tài liệu. Số job Đang chờ / Hoàn tất / Lỗi tính theo **job OCR mới nhất** của mỗi tài liệu (tài liệu
đã chạy lại thành công không còn bị đếm là lỗi).

**Hàng đợi xử lý** (FR-11, D-20): chỉ job **OCR, Trích xuất trường, Gợi ý danh mục** có nút **Chạy lại** (khi lỗi) và
**Dừng** (khi đang chờ/chạy); job nhập hàng loạt, gửi email chỉ xem. Số ngày lưu đặt ở Quản trị → Cấu hình (7–365).

**Nhập hàng loạt** (P2-08): ZIP được phép có một thư mục bọc ngoài (nén cả thư mục). File tải lên chỉ nằm ở vùng tạm
trong lúc lô chạy; lô kết thúc (thành công, lỗi hay bị dừng) thì vùng tạm bị xóa — file lỗi chỉ còn dòng ghi nhận trong
báo cáo, không chiếm chỗ trên máy chủ. Muốn nhập lại file lỗi thì tải lô mới.

**Cấu hình email trên giao diện** (FR-14, v0.18): mục 4.4.

**OCR** (v0.21): trang scan nằm ngang / lộn ngược được tự xoay thẳng trước khi đọc (mục 9.3); ký tự NUL trong lớp chữ PDF
được bỏ, điểm tin cậy NaN được chuẩn hóa (trước đây làm job lỗi trên PostgreSQL).

### Chức năng v1.1.0 (cải tiến sau kiểm thử thêm)

- **Số dòng mỗi trang**: mọi danh sách có phân trang chọn được 10 / 20 / 50 / 100 dòng (mặc định 20).
- **Nhật ký**: mặc định 30 ngày gần nhất (ô Từ ngày điền sẵn); xem cũ hơn thì đổi Từ ngày, Đến ngày. Mở từ trang Người
  dùng / Nhóm quyền thì hiện toàn bộ nhật ký của người đó.
- **Bộ lọc**: Tổng quan và Tài liệu về Tất cả khi mở từ menu, tải lại trang, đăng nhập lại; nút **Quay lại** từ trang chi
  tiết vẫn giữ bộ lọc đang dùng.
- **Xóa, khôi phục, trả lại** (BR-31) và **Danh sách tài liệu** ở trang Thống kê: xem các mục ở trên.

### Chức năng v1.0.0–v1.0.1 (SDD v1.0.0, sau kiểm thử hộp đen)

Không thêm chức năng; các quy tắc dưới đây do sửa lỗi kiểm thử hộp đen (BR-28…BR-30 trong
[docs/BUSINESS_RULES.md](docs/BUSINESS_RULES.md), quyết định D-23, D-24 trong SDD).

**Mượn hồ sơ** (P2-07, D-23): mỗi lần mượn tối đa **90 ngày** (`BORROW_MAX_DAYS`); không gửi được yêu cầu thứ hai trùng
thời gian khi yêu cầu trước của mình còn chờ duyệt; mục đích tối đa 500 ký tự. Khi **Duyệt**, hệ thống kiểm lại tài
liệu còn xuất bản và còn bản cứng ở kho/kệ thật; lý do **Từ chối** tối thiểu 5 ký tự. Mỗi lượt đã duyệt/từ chối lưu vị
trí kho lúc đó (cột Vị trí của lịch sử mượn không đổi khi chuyển kho sau này). Hồ sơ **đang được mượn** thì ô chọn vị
trí kho bị khóa; còn yêu cầu chờ duyệt thì không chuyển được sang "Không có bản cứng". Thông báo yêu cầu mượn mới chỉ
gửi Admin và Kiểm duyệt viên cùng phòng ban với tài liệu (BUG-20; v1.0.1 xóa thông báo gửi nhầm tạo trước v1.0.0 —
migration 0126).

**Duyệt, xuất bản** (P2-01, D-24): người gửi duyệt (kể cả Admin tự tải lên) muốn sửa tài liệu đang chờ duyệt phải bấm
**Rút lại** trước. Khi gửi duyệt, hộp thoại cảnh báo trang không có chữ và trường trích xuất chưa xác nhận. Tài liệu đã
hủy xuất bản rồi bị sửa thì khi **Xuất bản** lại phải tích đủ 4 mục kiểm tra; Lịch sử duyệt ghi "Xuất bản lại sau khi
sửa nội dung".

**Tìm kiếm** (FR-06): trang có đủ mọi từ là khớp, không cần đúng thứ tự; trang có cả cụm nguyên văn xếp trước; tài liệu
có Số, ký hiệu khớp câu tìm có nhãn "Khớp số, ký hiệu". Danh sách tài liệu, Người dùng, tìm người để chia sẻ, Nhật ký,
Hướng dẫn sử dụng tìm **không phân biệt dấu** ("hop dong" khớp "Hợp đồng").

**Giao diện:** bộ lọc ở Nhật ký, Người dùng, Mượn hồ sơ nằm trên đường dẫn (tải lại hoặc quay lại vẫn giữ); hộp thoại
đang nhập dở hỏi "Bỏ dữ liệu đang nhập và đóng hộp thoại?" khi bấm ra ngoài hoặc Esc; chi tiết nhật ký là bảng
Trước/Sau nhãn tiếng Việt; tab Tài liệu đi kèm báo file trùng nội dung; gợi ý danh mục ghi lý do khi không có gợi ý;
Thống kê tách "Lượt xuất bản" và "Tài liệu được xuất bản"; lỗi kiểm tra dữ liệu (422) hiện bằng tiếng Việt.

## 4. Phát triển hằng ngày

```powershell
# Terminal 1: API (cần PostgreSQL + Redis, hoặc SESSION_BACKEND=memory cho dev)
cd backend; .\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
# Terminal 2: worker (+ beat)
$env:WORKER_OCR_PROFILES="print,handwriting"   # nạp sẵn cả engine chữ in và chữ viết tay
.\.venv\Scripts\celery.exe -A app.workers.celery_app:celery_app worker -Q default,ocr,ocr_hw -P solo -l info
.\.venv\Scripts\celery.exe -A app.workers.celery_app:celery_app beat -l info
# Terminal 3: React (Vite proxy /api -> 127.0.0.1:8000)
cd frontend; npm run dev        # http://localhost:5173
```

Worker phải nghe cả `ocr_hw` (chữ viết tay, P2-03); thiếu hàng đợi nào thì job loại đó đứng "Đang chờ". Profile có cờ
tính năng đang tắt (vd. `handwriting`) được bỏ qua khi nạp sẵn.

Khi đổi API — kể cả chỉ sửa docstring của endpoint, vì FastAPI lấy docstring làm mô tả trong OpenAPI:
`python scripts/export_openapi.py` rồi `npm run gen:api` và commit cả `docs/openapi.json` lẫn `schema.d.ts`
(CI `frontend.yml`, check `openapi-drift`, báo lỗi nếu lệch).

### 4.1 Thêm một tính năng P2/P3 (Đặc tả đề tài 4.9)
1. Backend: tạo `app/modules/<tên>/` 4 lớp + `module.py` với `feature="<tên>"`; thêm **1 dòng** vào `app/registry.py`,
   tên cờ vào `config.ALL_FEATURES` và `.env.example`; migration riêng `alembic/versions/01xx_p2_<tên>.py`.
2. Frontend: tạo `src/features/<tên>/manifest.tsx` (lazy), thêm **1 dòng** vào `src/app/registry.ts`.
3. Không sửa file của module lõi; cắm vào slot/route/event/job kind sẵn có.

### 4.2 Quy ước giao diện (sáng/tối, icon)

- **Màu chỉ dùng biến CSS** trong `src/shared/styles/global.css` (`--c-surface`, `--c-text`, `--c-muted`,
  `--c-border`, `--c-primary`, `--tone-*`, `--chart-*`...). Mỗi biến có giá trị sáng (`:root`) và tối
  (`:root[data-theme="dark"]`). Viết cứng `#fff`, `#334155`... thì nền tối sẽ sai màu. Ngoại lệ có chủ đích:
  trang scan dùng `--c-paper` (luôn trắng, vì là nội dung); sidebar và nửa trái trang đăng nhập vốn tối ở cả hai chế độ.
- Thêm màu mới: khai báo biến ở **cả hai** khối trong `global.css`, chọn giá trị tối riêng (không đảo màu tự động).
- **Biểu đồ Chart.js** không đọc được `var(--x)`: lấy màu bằng `cssVar("--chart-…")` (`src/shared/theme.ts`) và
  gắn `key={theme}` (từ `useTheme()`) để vẽ lại khi đổi chế độ — xem `DashboardPage.tsx`. Một chuỗi số liệu dùng
  `--chart-series-1`; màu trạng thái luôn kèm icon + chữ.
- **Icon:** `lucide-react`, luôn `aria-hidden`. Nút chỉ có icon phải có `aria-label` (và `title`). Không đổi tên hiển
  thị của nút mà test đang tìm (`get_by_role(..., name=...)` của Playwright khớp **chuỗi con**: nhãn phụ như nút ẩn/hiện
  mật khẩu không được chứa chữ "Mật khẩu").
- Lớp dùng chung: `.btn` (+ `btn-primary`, `btn-danger`, `btn-ghost`, `btn-sm`, `btn-icon`), `.input/.select/.textarea`,
  `.card`, `.table`; component `PageHeader` (có `icon`), `EmptyState` (có `icon`), `Badge`, `Modal`, `Tabs` trong
  `src/shared/components/ui.tsx`. Không đặt `display: flex` trực tiếp lên `<td>` (lệch hàng bảng) — bọc bằng `<div className="row">`.
- Giao diện sáng/tối được đặt trước khi React chạy bởi `public/theme-init.js` (file tĩnh, vì CSP của Nginx chặn
  script inline). Đổi khóa lưu (`theme`) thì sửa cả file này lẫn `src/shared/theme.ts`.

### 4.3 VietOCR: chữ viết tay (P2-03) và chữ in (mục 9)

Tài liệu tick **"Chữ viết tay"** khi upload (hoặc "Chạy lại OCR – chữ viết tay" ở trang chi tiết) được OCR bằng
engine riêng trên hàng đợi `ocr_hw`. `OCR_HW_ENGINE=auto` (mặc định) chọn **VietOCR** nếu đã cài, không thì lùi về
PaddleOCR (`paddleocr-hw`, model chữ in — thường không đạt với chữ viết tay).

Cài VietOCR một lần (thêm PyTorch ~ vài trăm MB; **không** dùng `pip install vietocr` thường vì gói ghim Pillow cũ):

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-hw.txt -c constraints.txt
.\.venv\Scripts\python.exe -m pip install vietocr==0.3.13 --no-deps
.\.venv\Scripts\python.exe scripts\setup_handwriting.py           # tải model (~150 MB) vào cache + chạy thử
.\.venv\Scripts\python.exe scripts\setup_handwriting.py anh.jpg   # thử trên ảnh của bạn, in text nhận được
```

Model lưu ở `VIETOCR_CACHE_DIR` (mặc định `%USERPROFILE%\.cache\vietocr`), tải một lần, sau đó chạy không cần mạng.
Demo (mục 3) tự kiểm tra và in "Engine chữ viết tay: VietOCR" và "Engine chữ in: VietOCR" khi khởi động. Docker:
`worker` xử lý cả chữ in và chữ viết tay (hàng đợi `default,ocr,ocr_hw`) bằng image `docso-backend-hw` (PyTorch
CPU) — không còn `worker-hw` / `-Hw` riêng (trước đây quên `-Hw` thì job chữ viết tay chờ mãi); image của api/beat
không mang thêm. Chữ in dùng model `OCR_VIETOCR_CONFIG` (mặc định `vgg_seq2seq`), chữ viết tay dùng
`VIETOCR_CONFIG` (mặc định `vgg_transformer`); cả hai tải một lần vào cache. Hai engine dùng chung một model dò
dòng (`OCR_DET_MODEL`, đặt riêng cho chữ viết tay bằng `OCR_HW_DET_MODEL`) và đều chia dòng dài trước khi đọc
(`OCR_VIETOCR_MAX_RATIO`). Đo 02/11/2026 (engine chữ viết tay trên trang chữ in, cùng model): trước 45–100 s/trang
với model dò dòng bản server, nay 22–27 s/trang, độ chính xác không giảm (98,6% → 99,1% trên scan thật); worker
nạp cả hai engine tốn thêm ~0,9 GB RAM. Chưa có số liệu trên chữ viết tay thật (cần mẫu, mục đo bên dưới).
Trang **Nhập hàng loạt** cũng có ô "Tài liệu viết tay" cho lô scan viết tay.

**Đo độ chính xác (mục tiêu > 70%, D-06) ngay trên dữ liệu trong ứng dụng:** upload ảnh chữ viết tay → OCR tự chạy →
mở OCR Editor, sửa text cho **đúng hoàn toàn** với bản gốc (cả dấu, xuống dòng) → Lưu → chạy
`.\.venv\Scripts\python.exe eval\handwriting_from_app.py` (đọc database demo; `--database-url` cho nơi khác).
Script so text OCR thô với bản đã sửa, in độ chính xác từng trang và theo engine, ghi JSON vào `eval\reports\`.
Chưa đạt thì thử engine/cấu hình khác (`OCR_HW_ENGINE`, `VIETOCR_CONFIG`), chạy lại OCR các tài liệu đó
("Chạy lại OCR – chữ viết tay"), sửa lại và đo lại — script chỉ tính bản sửa mới hơn lần OCR gần nhất.

### 4.4 Gửi email: Gmail hoặc Mailpit (FR-18, v0.13)

Chia sẻ ra ngoài cần SMTP. Chưa đặt `SMTP_HOST` thì hộp thoại **Chia sẻ ra ngoài** báo "chưa cấu hình gửi email".
Email gửi bằng **job `EMAIL` trên worker chính** (hàng đợi `default`), nên worker phải đang chạy; thư có thể chờ khi
worker đang OCR tài liệu dài. Gửi lỗi → job `EMAIL_FAILED` ở Hàng đợi xử lý, danh sách link hiện "Gửi lỗi".

**Gmail** (gửi thật): bật xác minh 2 bước cho tài khoản Google → <https://myaccount.google.com/apppasswords> tạo
*App password* (16 ký tự) → thêm vào `.env` (Docker: thư mục gốc; demo/dev: `backend/.env`), rồi khởi động lại
API và worker:

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=ten.ban@gmail.com
SMTP_PASSWORD=abcdabcdabcdabcd     # app password, viết liền
SMTP_FROM=ten.ban@gmail.com
SMTP_STARTTLS=true
PUBLIC_BASE_URL=http://127.0.0.1:8080   # địa chỉ NGƯỜI NHẬN mở được (máy khác: IP/tên miền của server)
```

**Mailpit** (thử local, không gửi thật): `docker compose --profile tools up -d mailpit`, đặt `SMTP_HOST=mailpit`
(bản Docker) hoặc `127.0.0.1` (demo/dev), `SMTP_PORT=1025`, `SMTP_STARTTLS=false`; xem thư ở http://127.0.0.1:8025.
Không commit `.env` (có mật khẩu); mật khẩu SMTP chỉ ở backend, không bao giờ trả ra trình duyệt.

**Đổi cấu hình trên giao diện (v0.18):** Admin vào **Quản trị → Cấu hình hệ thống → Cấu hình email (SMTP)**, sửa,
bấm *Lưu cấu hình email* rồi nhập lại mật khẩu của mình; *Gửi email thử* gửi một thư tới email của Admin. Cấu hình
lưu trên giao diện được ưu tiên hơn `SMTP_*` trong `.env`; *Dùng cấu hình mặc định (.env)* xóa cấu hình đã lưu.
Cần đặt `SETTINGS_SECRET_KEY` (≥ 24 ký tự) trong `.env` để mã hóa mật khẩu SMTP lưu trong CSDL — bản sao lưu CSDL
không chứa khóa này nên không đọc được mật khẩu. Ở production: chỉ cổng 25/465/587/2525, máy chủ phải là địa chỉ
công khai, bắt buộc STARTTLS/SSL. Mỗi lần đổi, các Admin nhận thư báo (gửi bằng cấu hình cũ).

## 5. Kiểm thử và chất lượng

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q                         # SQLite tạm, session trên fakeredis
$env:TEST_REDIS_URL="redis://127.0.0.1:6379/15"   # session trên Redis thật (docker-start -Dev); DB 15 bị xóa mỗi test
$env:TEST_FEATURES="all"; .\.venv\Scripts\python.exe -m pytest -q; $env:TEST_FEATURES=$null   # NFR-09
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:55434/dms_test"   # chạy trên PostgreSQL
.\.venv\Scripts\ruff.exe check . ; .\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m mypy app scripts eval ; .\.venv\Scripts\lint-imports.exe

cd ..\frontend
npm run lint; npm run typecheck; npm run format:check; npm test; npm run build
npm run test:coverage                                            # báo cáo độ phủ: frontend/coverage/index.html

# E2E (khi demo đang chạy)
cd ..; backend\.venv\Scripts\python.exe -m playwright install chromium   # lần đầu
backend\.venv\Scripts\python.exe -m pytest tests\e2e --browser chromium
```

Độ phủ backend: thêm `--cov=app --cov-report=html` vào lệnh pytest (báo cáo ở `backend/htmlcov/index.html`).

Kiểm thử tải NFR-04 (p95 ≤ 2 giây) khi hệ thống đang chạy:

```powershell
backend\.venv\Scripts\python.exe tests/load/load_test.py --base http://127.0.0.1:8080 --users 20 --duration 60 --json load-result.json
```

Kế hoạch kiểm thử (tầng, tiêu chí vào/ra, quản lý lỗi bằng GitHub Issues): `docs/TEST_PLAN.md`. Thực nghiệm người dùng
(kịch bản, phiếu SUS, script tổng hợp): `docs/user-testing/`. Sinh lại từ điển dữ liệu sau khi đổi model:
`cd backend; .\.venv\Scripts\python.exe scripts/gen_data_dictionary.py`.

Đánh giá chất lượng OCR (NFR-08): xem `backend/eval/README.md`.

## 6. Chạy bằng Docker (Redis + Celery worker trong container, giống production)

Khác với demo ở mục 3 (session bộ nhớ + broker PostgreSQL), bản Docker chạy đúng kiến trúc SDD:
Redis giữ session đăng nhập (ADR-AUTH-003) và làm broker Celery; worker OCR, beat chạy trong container Linux.

### 6.1 Cài Docker Desktop trên Windows (một lần, cần quyền Administrator)

```powershell
# PowerShell "Run as administrator"
wsl --install --no-distribution          # bật WSL2 + Virtual Machine Platform -> KHỞI ĐỘNG LẠI MÁY
winget install -e --id Docker.DockerDesktop
```

Mở Docker Desktop, chấp nhận điều khoản (không cần đăng nhập), đợi góc dưới trái báo **Engine running**.
Windows Home không có Hyper-V nên Docker luôn chạy bằng WSL2 và **không hiện** tùy chọn "Use WSL 2 based engine" —
không cần chọn gì. Kiểm tra: `docker version` (Server: linux) và `wsl -l -v` (docker-desktop, VERSION 2).
RAM cho Docker do WSL2 tự cấp (mặc định ~50% RAM máy); worker OCR cần ~3–4 GB (nạp cả engine chữ in và chữ viết
tay, thêm ~0,9 GB so với chỉ chữ in), cả hệ thống nên có ≥ 6 GB.

### 6.2 Chạy

```powershell
cd D:\ProjectB_TLCN
.\docker-start.cmd -Demo        # lần đầu: tạo .env (mật khẩu ngẫu nhiên), build image ~10-20 phút, seed dữ liệu demo
.\docker-start.cmd              # các lần sau / môi trường thật: chỉ tạo admin nếu chưa có
.\docker-start.cmd -Dev         # mở Postgres 127.0.0.1:55433, Redis 127.0.0.1:6379, API :8000 (reload theo code)
.\docker-start.cmd -Build       # build lại image sau khi sửa code
.\docker-stop.cmd               # dừng (giữ dữ liệu)   -Down: xóa container   -Purge: XÓA HẾT dữ liệu
```

Không chạy song song với demo mục 3 trên cùng cổng 8080: `.\demo-stop.cmd` trước, hoặc chạy demo bằng `-Port 8081`.
Mật khẩu admin nằm trong `.env` (`DEMO_ADMIN_PASSWORD`). Tùy chọn `-Hw` cũ không còn cần: `worker` đã xử lý cả chữ
viết tay (lệnh vẫn nhận `-Hw` nhưng chỉ in thông báo); `docker-start` tự gỡ container `worker-hw` cũ (`--remove-orphans`).

**Thời gian build:** `-Build` thường chỉ 1–2 phút vì thư viện Python nằm trong cache build. Lần đầu, hoặc khi Docker
đã tự dọn cache (cache build gần ngưỡng mặc định ~20 GB), bước `pip install` phải tải lại PaddlePaddle, OpenCV,
PyTorch… mất 20–40 phút nếu mạng tới PyPI chậm — log vẫn chạy dòng `Downloading …` là không treo, **đừng hủy**
(hủy thì bước đó tải lại từ đầu). Image api/beat (`WITH_HW=0`) và worker (`WITH_HW=1`) dùng chung lớp thư viện
này (`ARG WITH_HW` khai báo sau bước `pip install` chung trong `backend/Dockerfile`), nên chỉ tải một lần. Để Docker giữ cache lâu hơn: Docker Desktop → Settings → Docker Engine, thêm
`"builder": { "gc": { "enabled": true, "defaultKeepStorage": "40GB" } }` → Apply & restart. Xem build đang chạy:
`docker buildx history ls`.

Lệnh thường dùng:

```powershell
docker compose ps                          # trạng thái (api/web/postgres/redis: healthy)
docker compose logs -f api worker          # log (worker sẵn sàng khi có dòng "celery@... ready")
docker compose up -d --scale worker=2      # thêm worker OCR (mỗi worker ~3-4 GB RAM)
docker compose exec redis redis-cli info keyspace   # session/hàng đợi trong Redis
```

| Container | Vai trò | Ghi chú ổn định |
|---|---|---|
| postgres | CSDL | volume `pgdata`; không mở cổng ra ngoài (trừ `-Dev`) |
| redis | session + broker | AOF (`appendonly yes`) → restart không mất session/job đang chờ; `noeviction` |
| migrate | `alembic upgrade head` rồi thoát | api/worker/beat chỉ chạy sau khi migrate thành công |
| api | FastAPI | healthcheck `/health`; Redis mất → API trả 503 `SERVICE_UNAVAILABLE` (không treo) |
| worker | Celery `-P solo`, hàng đợi `default,ocr,ocr_hw`, image `docso-backend-hw` (có VietOCR + PyTorch CPU) | worker chết giữa job → khi container khởi động lại tự nhận lại job dở (log "Nhận lại … job bị bỏ dở"); worker chết hẳn → beat gửi lại sau `JOB_STALE_SECONDS`; runner claim theo DB nên không chạy trùng; mất Redis → tự kết nối lại. Chạy nhiều worker ngoài Docker trên cùng máy: đặt `WORKER_NAME` khác nhau |
| beat | xóa vĩnh viễn tài liệu quá hạn thùng rác, dọn audit và job cũ (30 ngày), gửi lại job kẹt, nhắc quá hạn mượn, chuyển hết hiệu lực + nhắc trước hạn (mỗi giờ), thống kê | chỉ chạy **1** bản |
| web | Nginx + React, image `nginx-unprivileged` (chạy bằng người dùng thường, nghe 8080 trong container) | chỉ nghe `127.0.0.1:8080` (đổi `WEB_BIND` trong `.env`) |

### 6.3 Lên server thật

Hướng dẫn đầy đủ từng bước (VPS Ubuntu — ví dụ Google Cloud, production hiện chạy trên VPS VNPT từ 26/12; tên miền,
HTTPS, sao lưu ra ngoài, CI/CD): [docs/DEPLOY.md](docs/DEPLOY.md).

1. Sao chép `.env.docker.example` → `.env`, đặt mật khẩu mạnh, `ALLOWED_ORIGINS=https://ten-mien`, `WEB_BIND=127.0.0.1`.
2. Đặt reverse proxy HTTPS (Caddy/Nginx/Traefik) phía trước cổng `WEB_PORT`; cookie session là `Secure` khi `APP_ENV=production`.
3. `docker compose up -d --build` rồi `docker compose run --rm --no-deps api python scripts/seed_demo.py --admin-only`
   (ở production script từ chối tạo tài khoản demo và bắt buộc có `DEMO_ADMIN_PASSWORD`).
4. Sao lưu tự động đã chạy cùng `docker compose up -d` (service `backup`, mục 6.4). Đặt `BACKUP_DIR` ra ổ khác
   và chép định kỳ ra ngoài máy; chạy thử một lần khôi phục trước khi đưa vào dùng (NFR-03).

CI `compose.yml` chạy đúng quy trình này trên GitHub (build → up → E2E qua Nginx → restart Redis → sao lưu,
xóa dữ liệu, khôi phục).

### 6.4 Sao lưu và khôi phục (NFR-03)

Service `backup` (script `infra/backup/backup.sh`) mỗi ngày lúc `BACKUP_AT` (giờ **UTC**; mặc định `19:30` =
02:30 giờ Việt Nam) tạo một thư mục trong `BACKUP_DIR` (mặc định `./backups`, đã `.gitignore`):

| File | Nội dung |
|---|---|
| `db.dump` | `pg_dump -Fc` toàn bộ database |
| `storage.tar.gz` | toàn bộ volume `storage` (file gốc, ảnh trang) |
| `SHA256SUMS`, `info.txt`, `counts.txt` | checksum; thời điểm, revision Alembic, dung lượng; số dòng các bảng chính |
| `STATUS` | `OK`, `WARN` hoặc `FAILED` (chi tiết trong `STATUS.detail`, `verify.log`) |

**Mỗi bản sao lưu đều được tự thử khôi phục:** script khôi phục `db.dump` vào database tạm, so revision Alembic
và số bảng, kiểm tra `audit_logs` không nhiều hơn hiện tại (audit chỉ ghi thêm), kiểm tra mọi file mà database
tham chiếu đều có trong `storage.tar.gz`, rồi xóa database tạm. `WARN` khi thiếu file (chỉ xảy ra nếu purge xóa
file đúng lúc sao lưu); `FAILED` khi checksum/khôi phục lỗi. Giữ `BACKUP_KEEP` bản gần nhất không `FAILED`.

```powershell
docker compose logs backup                                   # lịch và kết quả các lần sao lưu
docker compose exec backup sh /backup/backup.sh run          # sao lưu ngay (vd. trước khi nâng cấp)
docker compose exec backup sh /backup/backup.sh list         # danh sách bản sao lưu + kết quả kiểm tra
```

Khôi phục (ghi đè database **và** storage bằng bản đã chọn):

```powershell
docker compose stop api worker beat                          # bắt buộc: không còn ai ghi dữ liệu
docker compose --profile tools run --rm restore 20261016-193000 --yes
docker compose up -d
```

Lệnh `restore` từ chối chạy nếu thiếu `--yes`, nếu bản đã chọn `FAILED` hoặc sai checksum, hoặc nếu còn kết nối
tới database (quên dừng api/worker/beat; `--force` để bỏ qua). Trước khi ghi đè, nó tự tạo bản `…-pre-restore`
của trạng thái hiện tại, nên khôi phục nhầm vẫn quay lại được. Thứ tự sao lưu là database trước, file sau: file
upload trong lúc sao lưu chỉ thành file thừa, không có bản ghi trỏ tới file thiếu.

Bản sao lưu nằm trên cùng máy thì không chống được hỏng ổ hay mất máy: chép `BACKUP_DIR` ra ngoài (ổ ngoài,
Google Drive, máy khác) theo lịch. Demo Windows (mục 3, `.demo\`) là dữ liệu thử, không sao lưu.

### 6.5 Phiên bản image và rollback

Triển khai tự động bằng GitHub Actions: xem 6.6.

Workflow `release.yml` build và đẩy 3 image lên GitHub Container Registry mỗi khi tạo tag phiên bản:

```powershell
git tag v1.0.1; git push origin v1.0.1      # hoặc Actions → release → Run workflow, nhập tag
```

Image: `ghcr.io/mowazee/docso-backend`, `docso-backend-hw`, `docso-web`, mỗi image có tag phiên bản và `latest`;
Trivy quét từng image, báo cáo ở artifact của lần chạy. Dùng image đã phát hành thay vì build tại chỗ — trong `.env`:

```
IMAGE_PREFIX=ghcr.io/mowazee/
IMAGE_TAG=v1.0.1
```

rồi `docker compose pull; docker compose up -d`. **Rollback:** đặt `IMAGE_TAG` về phiên bản trước và chạy lại hai lệnh
trên (migration chỉ thêm, phiên bản cũ vẫn chạy được trên CSDL mới). Không đặt hai biến thì compose build tại chỗ như cũ
(`docso-*:0.5`).

### 6.6 Triển khai tự động (CI/CD)

Quy trình: PR → CI xanh → merge vào `main` → tạo tag `vX.Y.Z` → workflow `release` build 3 image lên GHCR (một lần,
đúng code của tag) → workflow `deploy` SSH vào server chạy `projectb-deploy vX.Y.Z`. Server **không build** nữa, chỉ
tải image. `deploy` chỉ nhận tag nằm trên `main`; chưa đặt biến `DEPLOY_HOST` thì `release` chỉ phát hành image.

`scripts/deploy.sh` (cài trên server thành `projectb-deploy`) làm theo thứ tự: sao lưu → dọn image phiên bản cũ (giữ
bản đang chạy) → chuyển code (`compose.yaml`,
`infra/`) về đúng tag → đặt `IMAGE_PREFIX`, `IMAGE_TAG` trong `.env` → `docker compose pull` → `up -d` → chờ `/health`.
Bản mới không lên được thì **tự quay về phiên bản trước** và báo lỗi (workflow đỏ).

**Cài đặt một lần**

1. Trên máy của bạn, tạo khóa SSH riêng cho GitHub (không đặt passphrase):
   `ssh-keygen -t ed25519 -f deploy_key -N "" -C github-deploy` → được `deploy_key` (khóa riêng) và `deploy_key.pub`.
2. Trên server (SSH, user đang chạy Docker):
   ```bash
   cd /opt/projectb && git pull                     # lấy scripts/deploy.sh
   sudo install -m 755 scripts/deploy.sh /usr/local/bin/projectb-deploy
   # OS Login phải TẮT (kết quả trống hoặc FALSE) thì ~/.ssh/authorized_keys mới có hiệu lực
   curl -s -H "Metadata-Flavor: Google" http://metadata.google.internal/computeMetadata/v1/project/attributes/enable-oslogin; echo
   nano ~/.ssh/authorized_keys
   ```
   Thêm **một dòng** (thay phần `ssh-ed25519 AAAA...` bằng nội dung `deploy_key.pub`). `command=` ép khóa này chỉ chạy
   được script deploy, không mở được shell:
   ```
   command="/usr/local/bin/projectb-deploy",no-port-forwarding,no-agent-forwarding,no-X11-forwarding,no-pty ssh-ed25519 AAAA... github-deploy
   ```
3. Image trên GHCR: sau lần `release` đầu tiên, vào GitHub → hồ sơ → **Packages** → từng package `docso-backend`,
   `docso-backend-hw`, `docso-web` → Package settings → **Change visibility → Public** (repo đã công khai; image không
   chứa bí mật, `.env` không nằm trong image). Muốn giữ riêng tư thì trên server chạy một lần
   `docker login ghcr.io -u <github-user>` với token chỉ có quyền `read:packages`.
4. GitHub → repo → **Settings**:
   - *Secrets and variables → Actions → Variables*: `DEPLOY_HOST` = tên miền server, `DEPLOY_USER` = user SSH,
     `PUBLIC_URL` = `https://ten-mien`.
   - *Environments → New environment* `production` → *Environment secrets*: `DEPLOY_SSH_KEY` = toàn bộ nội dung file
     `deploy_key`; `DEPLOY_KNOWN_HOSTS` = kết quả lệnh chạy **trên server**
     `echo "<tên miền> $(cut -d' ' -f1,2 /etc/ssh/ssh_host_ed25519_key.pub)"` (ssh-keyscan trên Windows quá cũ cho OpenSSH 10). Có thể bật
     *Required reviewers* để mỗi lần triển khai phải bấm duyệt.
   - Xóa file `deploy_key` trên máy sau khi đã dán vào GitHub.

**Phát hành và triển khai**

```bash
git switch main && git pull
git tag v1.0.1 && git push origin v1.0.1          # release build image -> deploy tự chạy
```

Theo dõi ở tab **Actions** (`release` → job `deploy`). Lần đầu build image mất 20–40 phút, các lần sau nhanh nhờ cache.

**Rollback:** Actions → `deploy` → *Run workflow* → nhập tag cũ (vd. `v1.0.0`). Không build lại, chỉ đổi image.
Trên server cũng chạy tay được: `projectb-deploy v1.0.0`. Đổi sang VPS khác: cập nhật biến `DEPLOY_HOST`, `DEPLOY_USER`,
`PUBLIC_URL` và secret `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS` (docs/DEPLOY.md mục 9), rồi chạy `deploy` bằng tay với tag đang dùng.

Ghi chú: sau khi dùng quy trình này, thư mục `/opt/projectb` trên server đứng ở tag (detached HEAD) — đừng sửa code
hay `git pull` tay ở đó. Sửa `scripts/deploy.sh` thì chạy lại lệnh `sudo install ...` ở bước 2 sau khi triển khai.

## 7. Git, GitHub và CI

Repo: https://github.com/mowazee/ProjectB_TLCN (public từ 13/10/2026; nhánh chính `main`).

### 7.1 Quy trình làm việc (nhánh + Pull Request)

```powershell
git switch main; git pull                        # luôn bắt đầu từ main mới nhất
git switch -c feat/p2-05-nguong-phan-loai        # 1 nhánh / 1 việc: feat/..., fix/..., docs/..., ci/...
# ... sửa code, chạy test local (mục 5) ...
git add -A; git commit -m "feat(classification): ..."
git push -u origin HEAD
gh pr create --fill                              # hoặc mở PR trên web
gh pr checks --watch                             # xem CI chạy
# CI xanh + 1 bạn review "Approve" -> Squash and merge trên web (hoặc: gh pr merge --squash --delete-branch)
git switch main; git pull
```

Quy ước nhóm: **không push thẳng vào `main`**, **không merge khi CI đỏ**, mỗi PR có ít nhất 1 người review.

Repo public nên GitHub cho dùng ruleset. Ruleset `protect-main` (Settings → Rules → Rulesets, từ 13/10/2026) tự chặn:

| Luật | Ý nghĩa |
|---|---|
| Require a pull request | Không push thẳng vào `main`; cần **1 approve**, phải resolve hết comment; push thêm commit thì approve cũ bị hủy |
| Allowed merge methods: Squash | Chỉ "Squash and merge": cả PR thành 1 commit trên `main` |
| Require linear history | Lịch sử `main` thẳng, không có merge commit |
| Block force pushes, Restrict deletions | Không force-push, không xóa `main` |
| Bypass: Admin (chỉ qua PR) | Admin được merge PR khi chưa đủ điều kiện (vd. làm một mình, không ai approve); vẫn không push thẳng được |

Ruleset **chưa có** "Require status checks to pass": CI đỏ vẫn bấm merge được, nên quy ước "không merge khi CI đỏ"
vẫn phải tự giữ. Muốn GitHub tự chặn: sửa ruleset → bật *Require status checks to pass* → thêm các check
`lint`, `test`, `migrations`, `build`, `openapi-drift`, `e2e (mvp)` (không thêm `compose`: workflow này chỉ chạy
khi PR đổi Docker/infra, check bắt buộc mà không chạy sẽ treo PR ở "pending").

Squash merge làm commit trên nhánh khác commit trên `main` (cùng nội dung), nên sau khi merge xóa nhánh bằng
`git branch -D <nhánh>` (hoặc `gh pr merge --squash --delete-branch` làm luôn).

### 7.2 CI chạy những gì

| Workflow | Khi nào | Kiểm tra |
|---|---|---|
| `backend.yml` | mọi PR; push `main` khi đổi backend | ruff, mypy, import-linter, bandit, pip-audit (chặn); pytest × 6 tổ hợp cờ P2 trên PostgreSQL 18 + Redis thật, báo cáo độ phủ (artifact `backend-coverage`); Alembic upgrade → check → downgrade → upgrade |
| `frontend.yml` | mọi PR; push `main` khi đổi frontend/API | ESLint, tsc, Prettier, Vitest + độ phủ (artifact `frontend-coverage`), `npm audit` (chặn từ mức high), build; `openapi-drift` (types React phải khớp API) |
| `e2e.yml` | mọi PR | Playwright trên hệ thống thật × 3 tổ hợp cờ (MVP, P2 đợt 1, tất cả) |
| `compose.yml` | PR đổi Docker/infra; push `main` | build image → `docker compose up` → E2E qua Nginx → restart Redis → sao lưu, xóa dữ liệu, khôi phục (NFR-03) |
| `security.yml` | mọi PR; push `main` | gitleaks quét secret trên toàn bộ lịch sử Git (`.gitleaks.toml`); Trivy quét lỗ hổng thư viện, cấu hình Dockerfile, secret — chặn CRITICAL/HIGH có bản sửa |
| `release.yml` | tag `vX.Y.Z` hoặc chạy tay | build 3 image, đẩy lên GHCR, Trivy quét image (mục 6.5) |
| `deploy.yml` | gọi từ `release`; chạy tay để rollback | SSH vào server chạy `projectb-deploy <tag>` (chỉ tag nằm trên `main`), kiểm `/health` qua HTTPS (mục 6.6) |
| SonarCloud (Automatic Analysis) | mọi PR; `main` | check "SonarCloud Code Analysis": Quality Gate — 0 lỗi bảo mật/độ tin cậy mới, trùng lặp mã mới ≤ 3% (cấu hình `.sonarcloud.properties`) |

Mọi cách cài thư viện trong CI và Dockerfile dùng `pip install --only-binary :all:` (chỉ wheel, không chạy `setup.py`)
và `npm ci --ignore-scripts`; thêm thư viện chỉ có bản nguồn sẽ làm CI đỏ — chọn bản có wheel. Action bên thứ ba trong
workflow mới ghim bằng commit SHA. Quy ước đầy đủ: CONTRIBUTING.md.

Khi CI đỏ: mở PR → tab Checks → job đỏ → bước đỏ để xem log; hoặc `gh run view <id> --log-failed`. Báo cáo
gitleaks/Trivy/độ phủ nằm ở mục Artifacts của lần chạy. **PR không có check nào:** kiểm tra PR có xung đột với `main`
không (PR xung đột thì GitHub không chạy workflow `pull_request`) — merge `main` vào nhánh rồi đẩy lại; nếu không xung
đột, đẩy một commit rỗng `git commit --allow-empty -m "ci: kích hoạt lại CI"`.

### 7.3 Khóa phiên bản thư viện

`backend/constraints.txt` ghi đúng phiên bản đã kiểm thử; CI, Dockerfile và mục 2 đều cài với `-c constraints.txt`
(không có nó, CI từng tự kéo pydantic/FastAPI mới hơn máy dev → kết quả khác nhau). Nâng cấp thư viện = một PR riêng:
sửa phiên bản trong file, chạy test, để CI xác nhận.

## 8. Sự cố thường gặp

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| `docker-start` báo `failed to read .env: unexpected character "\x00"` | Dòng cuối `.env` được thêm bằng `echo ... >> .env` trong Windows PowerShell 5 (ghi UTF-16). Mở `.env` bằng VS Code, xóa dòng lỗi và gõ lại (lưu UTF-8); đừng dùng `echo >>` cho `.env` trên Windows. Lệnh `openssl` không có trên Windows: tạo chuỗi ngẫu nhiên bằng `python -c "import secrets; print(secrets.token_hex(32))"`. |
| Build image báo `ResolutionImpossible` / "conflicting dependencies" cho gói đã khóa trong `constraints.txt` | Thường không phải xung đột thật mà do mạng tới PyPI chậm (quá thời gian chờ của pip). Từ v0.21.1 Dockerfile đặt `PIP_DEFAULT_TIMEOUT=120`, `PIP_RETRIES=10`; vẫn lỗi thì chạy lại `.\docker-start.cmd -Build`. |
| Xóa vĩnh viễn / dọn thùng rác / dọn audit báo `audit_logs chỉ cho phép thêm mới` | Trigger append-only (0001) chặn mọi DELETE; migration 0121 (v0.21.1) cho phép xóa khi hệ thống bật cờ `app.audit_purge`. Cập nhật lên v0.21.1 (migration tự chạy). Rà tài liệu bị mất file do các lần xóa lỗi trước đó: `docker compose exec api python scripts/check_storage.py`. |
| Job OCR lỗi `OCR_ENGINE_UNAVAILABLE ... vocr.vn ... certificate has expired` | Máy mới chưa có model VietOCR, phải tải từ vocr.vn mà chứng chỉ của trang hết hạn (06/12/2026). Từ v0.21.2: vẫn ưu tiên vocr.vn, lỗi thì dùng cấu hình đóng gói trong mã và weights từ GitHub Release `vietocr-models-v1` (`VIETOCR_MIRROR_URL`, kiểm SHA-256). Tải một lần, lưu trong volume `models`; máy đã có volume không bị ảnh hưởng |
| Worker dừng ngay, log có `Application Control policy has blocked this file` | Windows Smart App Control chặn DLL (libpaddle, sklearn `_liblinear` — PaddleX tự import scikit-learn). Tắt Smart App Control (Windows Security → App & browser control) hoặc chạy worker bằng Docker (mục 6). |
| Worker khởi động rất lâu (~2 phút) | PaddleX kiểm tra nguồn model; giữ `OCR_MODEL_SOURCE_CHECK=false`. |
| `paddle` lỗi oneDNN | Dùng `paddlepaddle>=3.2,<3.3` (đã ghim trong requirements-ocr.txt). |
| Job đứng ở "Đang chờ" | Worker chưa chạy hoặc không nghe đúng hàng đợi (`default,ocr,ocr_hw`; bản Docker trước 02/11/2026 cần
`-Hw` cho `ocr_hw` — cập nhật code và `.\docker-start.cmd -Build`); beat gửi lại job kẹt sau `JOB_REQUEUE_AFTER_SECONDS`. |
| OCR quá chậm (hàng chục giây/trang) | Mức bình thường trên CPU: chữ in VietOCR `vgg_seq2seq` ~8–9 s/trang (`vgg_transformer` ~21–25 s), chữ viết tay ~22–27 s/trang. Chậm hơn nhiều: kiểm tra `OCR_DET_MODEL` trong `backend/.env` — để trống = model dò dòng bản server, chậm hơn nhiều so với mặc định `PP-OCRv5_mobile_det`. Job đang chạy có thể bấm **Dừng** ở trang chi tiết hoặc Hàng đợi xử lý (dừng sau trang hiện tại, các trang đã xong được giữ, bấm Chạy lại để làm lại). |
| `docker-start -Build` đứng lâu ở một bước (vd. 26/40) | Thường là bước `pip install` đang tải lại thư viện vì cache build đã bị dọn; mạng tới PyPI chậm thì mất 20–40 phút. Không hủy; xem mục 6.2 (Thời gian build) để Docker giữ cache lâu hơn. |
| Hàng đợi xử lý còn job của tài liệu đã xóa; Chạy lại báo không tìm thấy tài liệu | Bản trước 02/11/2026 (PR #27): cập nhật code và `.\docker-start.cmd -Build` (demo: chạy lại `demo-start`). |
| Demo: `admin / Admin@12345` báo sai mật khẩu (sau `-Reset`) | Terminal VS Code bật `python.terminal.useEnvFile` nạp `.env` của Docker vào terminal, nên lần `-Reset` đó tạo admin bằng `DEMO_ADMIN_PASSWORD` của Docker (đăng nhập được bằng mật khẩu đó). Từ 23/10/2026 `demo-start` bỏ biến này; tạo lại đúng mật khẩu: `.\demo-start.cmd -Reset` (xóa dữ liệu demo). |
| 403 `CSRF_FAILED` / `ORIGIN_REJECTED` | Truy cập khác origin cấu hình: thêm origin vào `ALLOWED_ORIGINS`; tải lại trang để lấy CSRF token mới. |
| `Cổng 8080 đang được dùng` | Demo đang chạy → `.\demo-stop.cmd`, hoặc `.\demo-start.cmd -Port 8081`. |
| Gõ `docker ...` báo "not recognized" | Terminal mở trước khi cài Docker nên PATH cũ: mở terminal mới (hoặc khởi động lại VS Code). `docker-start.cmd`/`docker-stop.cmd` tự xử lý được. |
| `docker-start` báo "Docker chưa chạy" | Mở Docker Desktop, đợi "Engine running". Lỗi WSL → `wsl --update` (admin) rồi khởi động lại. |
| Container worker restart liên tục | `docker compose logs worker`: thiếu RAM (tăng RAM cho Docker) hoặc không tải được model (mạng). Job vẫn nằm trong Redis, chạy lại khi worker lên. |
| API trả 503 `SERVICE_UNAVAILABLE` | Redis không truy cập được: `docker compose ps redis`, `docker compose restart redis`. |
| Sửa frontend nhưng demo vẫn hiện giao diện cũ | Demo phục vụ bản build: `.\demo-start.cmd -Rebuild` (hoặc `cd frontend; npm run build`) rồi Ctrl+F5. Bản Docker: `.\docker-start.cmd -Build`. |
| Một phần giao diện vẫn sáng khi bật nền tối | Màu bị viết cứng trong CSS/TSX: đổi sang biến (mục 4.2). Tìm nhanh: `grep -rnE "#[0-9a-fA-F]{3,6}" frontend/src --include=*.css`. |
| Chia sẻ ra ngoài báo "chưa cấu hình gửi email" | Chưa đặt `SMTP_HOST` trong `.env` (mục 4.4); đặt xong khởi động lại API và worker. |
| Danh sách link hiện "Đang gửi" mãi | Worker chưa chạy hoặc đang bận OCR — email là job `EMAIL` trên hàng đợi `default` (mục 4.4). |
| Link hiện "Gửi lỗi" / job `EMAIL_FAILED` | Sai `SMTP_USER`/`SMTP_PASSWORD` (Gmail phải dùng app password, không phải mật khẩu đăng nhập), sai cổng/STARTTLS, hoặc máy không ra được Internet. |
| Người nhận mở link báo "Link không còn hiệu lực" | Link hết hạn, đã thu hồi, tài liệu bị hủy xuất bản/rút lại/xóa — tạo link mới. Link trỏ về `127.0.0.1`: sửa `PUBLIC_BASE_URL` thành địa chỉ người nhận truy cập được. |
| Gửi duyệt báo "cần khai báo tài liệu có bản cứng hay không" | Bật `borrowing` (D-12): chọn Có (kèm kho/kệ) hoặc Không (Kho chung) trong hộp thoại Gửi duyệt. |
| Nhập hàng loạt báo `MANIFEST_REQUIRED` | Từ v0.15 lô phải có `manifest.csv` (chọn cùng các file, đặt ở gốc ZIP, hoặc để chung thư mục với các file rồi nén cả thư mục - từ v0.19; mục 3 Nhập hàng loạt). |
| Báo cáo lô ghi `NOT_IN_MANIFEST` | File có trong lô nhưng không có dòng nào trong `manifest.csv` (cột `file_name` hoặc `attachments`) nên bị bỏ qua. |
| Gửi duyệt báo "Hãy chọn hiệu lực" / `INVALID_VALID_UNTIL` | Chọn hiệu lực trong hộp thoại (FR-19); "đến ngày" phải từ hôm nay trở đi. |
| Đổi hiệu lực báo `REASON_REQUIRED` | Tài liệu đã duyệt/xuất bản: nhập lý do ít nhất 5 ký tự. |
| Không thấy tài liệu trong danh sách/tìm kiếm | Kiểm tra bộ lọc; nếu đã bỏ tích **Hiện tài liệu hết hiệu lực** thì tài liệu hết hiệu lực bị ẩn. |
| Báo cáo lô nhập cũ / job cũ biến mất | Hàng đợi chỉ giữ 30 ngày (`JOB_RETENTION_DAYS`). |
| Thùng rác còn tài liệu "đã quá hạn" | Lượt dọn chạy mỗi giờ, trong vòng 1 giờ sau khi beat khởi động sẽ xóa (tài liệu còn job đang chạy thì để lượt sau). Bản trước 11/11/2026 dọn 24 giờ/lần nên sau mỗi lần build lại phải chờ đủ 24 giờ: cập nhật code và `.\docker-start.cmd -Build`. |
| Trang Thống kê toàn số 0 cho các ngày trước | Beat chưa chạy lần nào (tổng hợp mỗi giờ, lần đầu tính bù 90 ngày); hôm nay vẫn tính trực tiếp. |
| npm báo xung đột TypeScript | Giữ `typescript ~5.9` (typescript-eslint và openapi-typescript chưa hỗ trợ TS 6/7). |

## 9. Cải thiện OCR tiếng Việt có dấu (đã làm 21/10/2026, phương án 1 + 2 + 3)

Chữ in (scan) giờ đọc bằng **VietOCR**: PaddleOCR chỉ dò dòng, VietOCR (huấn luyện riêng tiếng Việt) đọc chữ. Đi kèm
có lọc ký tự lạ và sửa một lỗi chống nghiêng có từ trước. Chữ viết tay chưa đo lại (mục 4.3).

### 9.1 Kết quả đo (`eval/ocr_eval.py`, CPU laptop, 200 DPI)

| Cấu hình | Scan thật (3 trang Quyết định 02/2025/QĐ-TTg) | Trang tổng hợp rõ / khó / độ phân giải thấp | WER scan thật | Giây/trang |
|---|---|---|---|---|
| PaddleOCR `latin_PP-OCRv5_mobile_rec` (trước đây) | 87,7% | 88,1% / 87,7% / 88,1% | 0,53 | ~4 |
| **VietOCR `vgg_seq2seq`** (mặc định mới) | **98,2%** | 99,5% / 99,2% / 99,7% | 0,08 | ~8–9 |
| VietOCR `vgg_transformer` (`OCR_VIETOCR_CONFIG`) | 99,1% | 99,7% / 98,7% / 99,6% | 0,04 | ~21–25 |

Mục tiêu NFR-08 (scan in > 90%) **đạt** trên cả mẫu thật và mẫu tổng hợp. Trên demo, file scan 17 trang của nhóm OCR
xong trong 226 s (trước đây 67 s với PaddleOCR nhưng mất gần hết chữ có dấu chồng). Ground truth mẫu thật chép tay
từ ảnh; trang tổng hợp sinh bằng `eval/make_pages.py` (eval/README.md). Dữ liệu không commit (`eval/data`).

### 9.2 Đã thay đổi gì và vì sao

1. **Phương án 1 — VietOCR cho chữ in** (`OCR_ENGINE=auto`: VietOCR nếu đã cài, không thì PaddleOCR).
   - Chẩn đoán lại: model PaddleOCR `latin_PP-OCRv5_mobile_rec` (đổi sang ở v0.10 để tăng tốc) **không có chữ có dấu
     chồng** trong bảng ký tự: "CỘNG HÒA XÃ HỘI" thành "CNG HOÀ X HI" mà độ tin cậy vẫn ~97%. Chỉ số "bỏ dấu" của eval
     (88%) cho thấy lỗi là *mất cả chữ cái*, không chỉ sai dấu.
   - VietOCR được huấn luyện trên đoạn chữ ngắn: dòng A4 (~25:1) bị **cụt đuôi** khi giải mã. Engine chia dòng dài tại
     khoảng trắng giữa từ (`OCR_VIETOCR_MAX_RATIO=12`, đo 8/12/16 → 12 tốt nhất) rồi ghép lại: 80% → 92%.
   - Bảng ký tự VietOCR không có ngoặc kép cong: "?" ở vị trí mở/đóng ngoặc được đổi thành `"`.
   - Đã thử nới khung dòng trên/dưới (chẩn đoán cũ 9.1.3): **kém đi** (lấn nét dòng kề), nên không dùng.
2. **Phương án 2 — độ phân giải.** 300 DPI **không** tốt hơn 200 DPI với bản scan gốc ~200 DPI (phóng nội suy không
   thêm chi tiết): giữ `OCR_RENDER_DPI=200`. Ảnh trang hẹp hơn `OCR_UPSCALE_MIN_WIDTH=1600` px (ảnh chụp, scan nén)
   được phóng to tối đa 2 lần: tác dụng nhỏ (+0,25 điểm trên ảnh ~120 DPI).
3. **Phương án 3 — lọc ký tự lạ** (`ocr/domain/charset.py`): bỏ ký tự ngoài bảng chữ tiếng Việt + số + dấu câu (chữ
   Hán, Kirin, Latin mở rộng "ǎ"…), hạ độ tin cậy dòng đó và đưa trang vào **Cần xem lại**. Áp cho mọi engine.
   v0.21.3 bỏ thêm dòng **bịa chữ** (`ocr/domain/hallucination.py`): VietOCR đọc dòng chấm trống "......" của biểu mẫu
   thành chuỗi tiếng Anh lặp lại ("Contransitionalism CONTRANSITIONALISTS"). Nhận diện: một dòng toàn chữ Latin không
   dấu có hai từ ≥ 10 chữ cùng 8 chữ đầu, và các dòng Latin không dấu khác trên trang có từ cùng gốc đó; bỏ qua email,
   URL. Trang có dòng bị bỏ vào **Cần xem lại**. Kết quả OCR đã lưu không tự đổi — chạy lại OCR trang/tài liệu đó.
4. **Sửa lỗi chống nghiêng (phát hiện khi đo):** bước tiền xử lý xoay *cùng chiều* độ nghiêng nên trang nghiêng 1°
   thành 2°, và ước lượng góc sai vài độ trên ảnh nhiễu. Nay dùng phương pháp hình chiếu ngang và xoay ngược đúng
   góc. Riêng sửa này đưa VietOCR trên scan thật từ 92% lên 98%.

### 9.3 Cấu hình

- **Tự xoay thẳng trang (v0.21):** trang scan nằm ngang / lộn ngược được nhận biết bằng model hướng trang
  `PP-LCNet_x1_0_doc_ori` của PaddleOCR (~0,02–0,08 s/trang) và xoay thẳng trước khi OCR; ảnh trang lưu là ảnh đã
  xoay. Kết quả job ghi `rotated_pages`. Tắt bằng `OCR_AUTO_ROTATE=false`; ngưỡng `OCR_ORIENTATION_MIN_SCORE=0.6`.
  Đo trên một trang chữ xoay ngang: điểm tin cậy 14,7 → 85,9.
- `OCR_VIETOCR_CONFIG=vgg_seq2seq` (mặc định, ~8 s/trang) hoặc `vgg_transformer` (thêm ~1 điểm, chậm ~3 lần).
- Docker: `worker` dùng image `docso-backend-hw` (mục 4.3). Máy chưa cài VietOCR → chữ in lùi về PaddleOCR; demo in
  cảnh báo khi khởi động.
- `ocr_results.engine_version` ghi engine/model của từng trang (vd. `vietocr 0.3.13 vgg_seq2seq`). Tài liệu OCR trước
  đây giữ kết quả cũ: bấm **Chạy lại OCR** để đọc lại bằng VietOCR.
- Độ tin cậy của VietOCR thấp hơn PaddleOCR trên cùng trang (~86 so với ~97) dù đúng hơn nhiều; nên hiệu chỉnh lại
  `NEEDS_REVIEW_THRESHOLD` bằng `eval/calibrate_threshold.py` trên tập dev khi đã có ≥ 30 trang thật.

### 9.4 Lỗi còn lại và bước tiếp theo

Lỗi còn lại chủ yếu là nhầm dấu hỏi/ngã/huyền ("rủi" → "rúi", "tổn" → "tồn") và rơi dấu câu cuối dòng. Chỉ làm tiếp
nếu số liệu trên tập thật lớn hơn chưa đạt:

| # | Phương án | Công sức | Ghi chú |
|---|---|---|---|
| 4 | Sửa lỗi sau OCR bằng mô hình ngôn ngữ tiếng Việt, chỉ trên từ độ tin cậy thấp | vừa | dễ sửa nhầm tên riêng, số hiệu; lưu như một phiên bản `ocr_corrections` |
| 5 | Fine-tune VietOCR bằng các dòng đã sửa trong OCR Editor | lớn | cần GPU (Colab); hợp học kỳ sau, nhất là chữ viết tay |
| 6 | VLM (PaddleOCR-VL, Vintern) hoặc OCR đám mây tiếng Việt | vừa | cần GPU hoặc gửi hồ sơ ra ngoài |
| 7 | Hướng dẫn người dùng scan ≥ 200 DPI, không bóng/nghiêng | không code | — |

Đo lại sau mỗi thay đổi: `python eval/ocr_eval.py --split test` (đổi cấu hình bằng biến môi trường, eval/README.md).
