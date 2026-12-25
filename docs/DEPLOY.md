# Hướng dẫn triển khai lên server (production)

Tài liệu này hướng dẫn đưa hệ thống lên một VPS có tên miền riêng, chạy HTTPS, sao lưu tự động, rồi chuyển sang
triển khai tự động bằng GitHub Actions. Ví dụ dùng **Google Cloud Compute Engine + Ubuntu Server**, nhưng các bước
từ 2 trở đi dùng được cho mọi VPS Ubuntu. Production của dự án chạy trên Google Cloud từ 04/12/2026 và chuyển sang
**VPS VNPT** từ 26/12/2026 (cùng các bước từ mục 2; v1.0.1 là lần phát hành tự động đầu tiên trên VPS mới). Khi đổi
VPS: dựng server mới theo mục 2–8, chuyển CSDL và file bằng sao lưu/khôi phục, rồi cập nhật biến `DEPLOY_HOST`,
`DEPLOY_USER`, `PUBLIC_URL` và secret `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS` (mục 9) trước khi tạo tag mới.

Trong tài liệu, `ten-mien.vn` là tên miền mẫu, `203.0.113.10` là IP mẫu: thay bằng của bạn.

## Mục lục

1. [Kiến trúc khi chạy production](#1-kiến-trúc-khi-chạy-production)
2. [Chuẩn bị VM và tên miền](#2-chuẩn-bị-vm-và-tên-miền)
3. [Chuẩn bị server](#3-chuẩn-bị-server)
4. [Cài Docker](#4-cài-docker)
5. [Lấy code và tạo `.env`](#5-lấy-code-và-tạo-env)
6. [Build, chạy và tạo tài khoản admin](#6-build-chạy-và-tạo-tài-khoản-admin)
7. [HTTPS bằng Caddy](#7-https-bằng-caddy)
8. [Sao lưu ra ngoài server](#8-sao-lưu-ra-ngoài-server)
9. [Triển khai tự động (CI/CD)](#9-triển-khai-tự-động-cicd)
10. [Vận hành hằng ngày](#10-vận-hành-hằng-ngày)
11. [Sự cố thường gặp](#11-sự-cố-thường-gặp)

---

## 1. Kiến trúc khi chạy production

```
Trình duyệt ──https (443)──► Caddy (cài trên Ubuntu)
                               • giữ chứng chỉ HTTPS (Let's Encrypt, tự gia hạn)
                               • chuyển tiếp ──► 127.0.0.1:8080
                                                    │
                ┌────────────── Docker Compose ─────┼──────────────────────────┐
                │  web: Nginx ◄─────────────────────┘                          │
                │    /       → giao diện React                                 │
                │    /api/…  → api (FastAPI) ──► postgres, redis               │
                │  worker (OCR, Celery) ◄── hàng đợi Redis                      │
                │  beat (việc định kỳ) · migrate (chạy migration rồi thoát)     │
                │  backup (sao lưu mỗi ngày 02:30, tự thử khôi phục)            │
                └───────────────────────────────────────────────────────────────┘
```

- **Nginx** nằm sẵn trong container `web` (cấu hình `infra/nginx/default.conf`, đóng vào image): phục vụ giao diện,
  chuyển `/api` tới backend, gắn header bảo mật. Chỉ nói HTTP và chỉ nghe `127.0.0.1:8080`.
- **Caddy** là lớp ngoài cùng, chỉ lo HTTPS. Bắt buộc có HTTPS vì ở production cookie đăng nhập có cờ `Secure`:
  truy cập bằng `http://` thì đăng nhập xong vẫn bị đẩy ra.
- PostgreSQL, Redis không mở cổng ra ngoài; chỉ các container nói chuyện với nhau trong mạng nội bộ của Docker.

## 2. Chuẩn bị VM và tên miền

### 2.1 Cấu hình VM

| Mục | Khuyến nghị | Lý do |
|---|---|---|
| Máy | Tối thiểu 2 vCPU, 8 GB RAM (vd. `e2-standard-2`); 4 vCPU, 16 GB nếu OCR nhiều | Worker OCR (VietOCR + PyTorch) cần 3–4 GB; cả hệ thống ~6–8 GB |
| Ổ đĩa | ≥ 50 GB | Image Docker ~10 GB + tài liệu, ảnh trang, bản sao lưu |
| Vùng | Gần người dùng (vd. `asia-southeast1` – Singapore cho Việt Nam) | Vùng ở Mỹ thêm ~200 ms mỗi request |
| Hệ điều hành | Ubuntu Server LTS | |

### 2.2 IP tĩnh

**VPC network → IP addresses** → dòng có *In use by* là VM, *Type* = Ephemeral → **⋮ → Promote to static IP
address**. IP tạm sẽ đổi khi tắt/bật máy, làm tên miền trỏ sai.

### 2.3 Mở cổng 80/443

**Compute Engine → VM instances → VM → Edit → Firewall**: tick **Allow HTTP traffic** và **Allow HTTPS traffic**.
Cổng 80 cần để Caddy chuyển mọi truy cập `http://` sang `https://` (mục 7) và để Let's Encrypt kiểm tra tên miền.
Thiếu cổng 80, chứng chỉ vẫn có thể cấp được qua cổng 443, nhưng ai gõ `http://ten-mien.vn` sẽ thấy trang không phản
hồi thay vì được chuyển sang HTTPS.

### 2.4 Trỏ tên miền

Ở trang quản lý DNS của nhà cung cấp tên miền, thêm bản ghi:

| Host | Loại | Giá trị | TTL |
|---|---|---|---|
| `@` | A | IP tĩnh | Mặc định |
| `www` | A | IP tĩnh | Mặc định |

Không xóa các bản ghi **NS** đang có. Kiểm tra từ máy của bạn (vài phút, chậm nhất ~1 giờ):

```powershell
nslookup ten-mien.vn 8.8.8.8
nslookup www.ten-mien.vn 8.8.8.8
```

Cả hai phải trả về IP tĩnh.

## 3. Chuẩn bị server

Từ đây trở đi, mọi lệnh chạy trong **cửa sổ SSH của VPS** (Google Cloud: nút **SSH** cạnh tên VM).

```bash
sudo apt update && sudo apt -y upgrade
sudo timedatectl set-timezone Asia/Ho_Chi_Minh
sudo apt -y install unattended-upgrades git        # tự cài bản vá bảo mật
```

Swap 2 GB (đủ cho máy 8–16 GB RAM; tránh tiến trình bị tắt khi RAM tăng đột ngột):

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swappiness.conf && sudo sysctl -p /etc/sysctl.d/99-swappiness.conf
free -h && df -h /
```

## 4. Cài Docker

```bash
curl -fsSL https://get.docker.com | sudo sh
# Nếu báo chưa hỗ trợ phiên bản Ubuntu: sudo apt -y install docker.io docker-compose-v2
sudo usermod -aG docker $USER          # rồi ĐÓNG SSH và mở lại
sudo systemctl enable --now docker
docker version && docker compose version && docker run --rm hello-world
```

`docker version` phải có cả **Client** và **Server**; `hello-world` in ra *Hello from Docker!*.

## 5. Lấy code và tạo `.env`

```bash
sudo mkdir -p /opt/projectb /opt/projectb-backups
sudo chown $USER /opt/projectb
git clone https://github.com/mowazee/ProjectB_TLCN.git /opt/projectb
cd /opt/projectb
cp .env.docker.example .env
sed -i "s|^POSTGRES_PASSWORD=__RANDOM__|POSTGRES_PASSWORD=$(openssl rand -hex 24)|" .env
sed -i "s|^DEMO_ADMIN_PASSWORD=__RANDOM__|DEMO_ADMIN_PASSWORD=$(openssl rand -hex 12)|" .env
chmod 600 .env
nano .env
```

Sửa các dòng sau (mỗi biến chỉ được xuất hiện **một lần**; file mẫu đã có sẵn `PUBLIC_BASE_URL` ở dưới — sửa dòng
đó, đừng thêm dòng mới):

```ini
APP_ENV=production
ALLOWED_ORIGINS=https://ten-mien.vn,https://www.ten-mien.vn
PUBLIC_BASE_URL=https://ten-mien.vn
WEB_BIND=127.0.0.1
WEB_PORT=8080
BACKUP_DIR=/opt/projectb-backups
```

Email (chia sẻ tài liệu ra ngoài + quên mật khẩu). Để trống `SMTP_HOST` thì hai chức năng tự ẩn, bổ sung sau được:

```ini
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=dia-chi@gmail.com
SMTP_PASSWORD=<app password 16 ký tự, viết liền>
SMTP_FROM=dia-chi@gmail.com
SMTP_STARTTLS=true
```

Khóa mã hóa để Admin đổi cấu hình email ngay trên giao diện (Cấu hình hệ thống → Cấu hình email), không phải sửa
`.env` nữa (v0.17):

```bash
echo "SETTINGS_SECRET_KEY=$(openssl rand -hex 32)" >> .env
```

Đặt một lần và **giữ nguyên** (đổi khóa thì cấu hình email đã lưu trên giao diện phải nhập lại). Có khóa này thì
các dòng `SMTP_*` có thể để trống và cấu hình hoàn toàn trên giao diện.

App password: bật xác minh 2 bước cho tài khoản Google → https://myaccount.google.com/apppasswords → tạo. Google Cloud
chặn cổng 25 nhưng cổng 587 của Gmail dùng bình thường.

Kiểm tra (`ALLOWED_ORIGINS` không có `/` ở cuối; `PUBLIC_BASE_URL` chỉ một dòng):

```bash
grep -E "^(APP_ENV|ALLOWED_ORIGINS|PUBLIC_BASE_URL|WEB_BIND|BACKUP_DIR|SMTP_HOST)=" .env
```

## 6. Build, chạy và tạo tài khoản admin

```bash
cd /opt/projectb
docker compose up -d --build          # lần đầu 20–40 phút; đừng tắt SSH / Ctrl+C
docker compose ps                     # api, web, postgres, redis: healthy; worker, beat, backup: Up
curl -s http://127.0.0.1:8080/health; echo      # {"status":"ok"}
docker compose run --rm --no-deps api python scripts/seed_demo.py --admin-only
docker compose logs worker | grep -i ready      # worker OCR sẵn sàng: "celery@... ready"
```

`migrate` không có trong `docker compose ps` là đúng: chạy migration xong thì thoát.

Lệnh `seed_demo.py --admin-only` tạo 4 vai trò, một phòng ban mặc định và tài khoản **`admin`** với mật khẩu là
`DEMO_ADMIN_PASSWORD` trong `.env` (xem bằng `grep "^DEMO_ADMIN_PASSWORD=" .env`). Ở production script từ chối tạo
tài khoản demo. Chạy lại không sao (đã có admin thì bỏ qua).

> Bước này build image ngay trên server. Sau khi cài CI/CD (mục 9), server chỉ tải image đã build sẵn.

## 7. HTTPS bằng Caddy

```bash
sudo apt update && sudo apt -y install caddy
sudo nano /etc/caddy/Caddyfile
```

Xóa nội dung mặc định, dán:

```
ten-mien.vn {
    encode gzip
    header Strict-Transport-Security "max-age=31536000"
    reverse_proxy 127.0.0.1:8080
}

www.ten-mien.vn {
    redir https://ten-mien.vn{uri} permanent
}
```

Khối thứ hai chuyển `www` về địa chỉ chính, để người dùng luôn ở cùng một địa chỉ (cookie đăng nhập gắn theo tên miền).

**HTTP → HTTPS:** với tên miền khai báo như trên, Caddy tự nghe cổng 80 và chuyển mọi truy cập `http://` (giữ nguyên
đường dẫn) sang `https://` bằng mã 308, không cần cấu hình thêm; chỉ cần mở cổng 80 (mục 2.3). Dòng
`Strict-Transport-Security` (HSTS) báo trình duyệt từ lần sau tự dùng HTTPS cho tên miền này trong 1 năm, kể cả khi
người dùng gõ `http://`. Chỉ thêm HSTS khi HTTPS đã chạy ổn định.

Kiểm tra từ máy bất kỳ:

```bash
curl -sI http://ten-mien.vn/documents | head -3     # HTTP/1.1 308 Permanent Redirect + Location: https://ten-mien.vn/documents
curl -sI http://www.ten-mien.vn/ | grep -i location  # https://www.ten-mien.vn/ (rồi về https://ten-mien.vn/)
curl -sI https://ten-mien.vn/ | grep -i strict       # strict-transport-security: max-age=31536000
```

```bash
sudo caddy fmt --overwrite /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile      # Valid configuration
sudo systemctl enable caddy && sudo systemctl reload caddy
sudo journalctl -u caddy -n 50 --no-pager | grep -i "certificate obtained"
```

Phải có `certificate obtained successfully` cho cả hai tên miền. Cảnh báo `no OCSP stapling … no OCSP server specified
in certificate` là bình thường (Let's Encrypt đã bỏ OCSP từ 2025), bỏ qua.

Mở `https://ten-mien.vn`, đăng nhập `admin`, rồi **ngay lập tức**:

1. Đổi mật khẩu ở **Tài khoản của tôi**.
2. Xóa mật khẩu ban đầu khỏi server: `sed -i '/^DEMO_ADMIN_PASSWORD=/d' /opt/projectb/.env`
3. Tạo dữ liệu theo thứ tự: **Phòng ban → Danh mục → Người dùng** (người dùng cần có phòng ban để gán).

## 8. Sao lưu ra ngoài server

Container `backup` đã sao lưu CSDL + file tài liệu mỗi ngày lúc 02:30 vào `BACKUP_DIR`, tự thử khôi phục từng bản và
giữ 7 bản (chi tiết: [GUIDE.md](../GUIDE.md) mục 6.4). Bản sao lưu trên cùng server không chống được mất VM, nên chép
thêm lên Google Cloud Storage.

### 8.1 Chạy thử một bản

```bash
cd /opt/projectb
docker compose exec backup sh /backup/backup.sh run
docker compose exec backup sh /backup/backup.sh list      # trạng thái OK
```

### 8.2 Quyền ghi Cloud Storage cho VM

```bash
curl -s -H "Metadata-Flavor: Google" http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/scopes
```

Chỉ có `devstorage.read_only` → **Stop** VM → **Edit** → *Access scopes* → *Set access for each API* → *Storage*:
**Read Write** → **Save** → **Start**. Container và Caddy tự chạy lại; IP tĩnh giữ nguyên.

### 8.3 Bucket và lịch chép

```bash
gcloud storage buckets create gs://<ten-bucket> --location=<vùng của VM> \
  --uniform-bucket-level-access --public-access-prevention
echo '{"rule":[{"action":{"type":"Delete"},"condition":{"age":30}}]}' > /tmp/lifecycle.json
gcloud storage buckets update gs://<ten-bucket> --lifecycle-file=/tmp/lifecycle.json   # tự xóa bản > 30 ngày
sudo $(which gcloud) storage rsync -r /opt/projectb-backups gs://<ten-bucket>/backups  # chép thử
which gcloud
sudo crontab -e
```

Thêm vào cuối (thay đường dẫn `gcloud` bằng kết quả `which gcloud`):

```
0 4 * * * /snap/bin/gcloud storage rsync -r /opt/projectb-backups gs://<ten-bucket>/backups >> /var/log/projectb-backup-sync.log 2>&1
```

### 8.4 Snapshot ổ đĩa (nên làm)

**Compute Engine → Snapshots → Snapshot schedules → Create** (hằng ngày, giữ 7 ngày) → **Disks** → ổ của VM →
**Edit** → gắn lịch. Dùng để dựng lại cả server nếu cấu hình hỏng.

Nên **thử khôi phục một lần** khi chưa có dữ liệu quan trọng ([GUIDE.md](../GUIDE.md) mục 6.4).

## 9. Triển khai tự động (CI/CD)

### 9.1 Quy trình

```
PR → CI xanh → merge vào main
   → git tag vX.Y.Z && git push origin vX.Y.Z
   → workflow release: build 3 image MỘT LẦN trên GitHub, đẩy lên GHCR (ghcr.io/mowazee/docso-*)
   → workflow deploy: SSH vào server, chạy projectb-deploy vX.Y.Z
   → server: sao lưu → dọn image phiên bản cũ → chuyển code về đúng tag → pull image → up -d → chờ /health
             lỗi → tự quay về phiên bản trước, workflow báo đỏ
```

- `deploy` chỉ nhận tag nằm trên `main` (đã qua review và CI).
- Chưa đặt biến `DEPLOY_HOST` thì `release` chỉ phát hành image, không triển khai.
- Khóa SSH của GitHub bị giới hạn chỉ chạy được script deploy (`command=` trong `authorized_keys`): không mở được
  shell, không chuyển tiếp cổng.

### 9.2 Cài đặt một lần

**a) Tạo khóa SSH cho GitHub** (trên máy của bạn; khi hỏi passphrase thì nhấn Enter 2 lần để để trống):

```powershell
ssh-keygen -t ed25519 -f deploy_key -C github-deploy
```

Được `deploy_key` (khóa riêng — chỉ dán vào GitHub) và `deploy_key.pub` (khóa công khai — đặt lên server).

**b) Trên server:**

```bash
cd /opt/projectb && git pull
sudo install -m 755 scripts/deploy.sh /usr/local/bin/projectb-deploy
# OS Login phải tắt (kết quả trống hoặc FALSE), nếu không ~/.ssh/authorized_keys bị bỏ qua
curl -s -H "Metadata-Flavor: Google" http://metadata.google.internal/computeMetadata/v1/project/attributes/enable-oslogin; echo
nano ~/.ssh/authorized_keys
```

Thêm **một dòng** ở cuối file (thay `ssh-ed25519 AAAA...` bằng nội dung `deploy_key.pub`):

```
command="/usr/local/bin/projectb-deploy",no-port-forwarding,no-agent-forwarding,no-X11-forwarding,no-pty ssh-ed25519 AAAA... github-deploy
```

**c) GitHub → repo → Settings:**

| Nơi | Tên | Giá trị |
|---|---|---|
| Secrets and variables → Actions → **Variables** | `DEPLOY_HOST` | `ten-mien.vn` |
| | `DEPLOY_USER` | user SSH trên server (tên trước `@` ở dấu nhắc lệnh) |
| | `PUBLIC_URL` | `https://ten-mien.vn` |
| Environments → New environment `production` → **Environment secrets** | `DEPLOY_SSH_KEY` | toàn bộ nội dung file `deploy_key` |
| | `DEPLOY_KNOWN_HOSTS` | chạy **trên server**: `echo "ten-mien.vn $(cut -d' ' -f1,2 /etc/ssh/ssh_host_ed25519_key.pub)"` (ssh-keyscan trên Windows là bản cũ, báo `unsupported KEX method` với OpenSSH 10) |

Có thể bật *Required reviewers* cho environment `production` để mỗi lần triển khai phải bấm duyệt. Xóa file
`deploy_key` trên máy sau khi đã dán vào GitHub.

**d) Phát hành lần đầu và mở quyền tải image:**

```bash
git switch main && git pull
git tag v0.17.0 && git push origin v0.17.0
```

Image mới trên GHCR mặc định là **riêng tư**, nên lần triển khai đầu sẽ báo lỗi ở bước pull (script đã sao lưu rồi
dừng, hệ thống vẫn chạy bản cũ). Khi job `images` xong: GitHub → hồ sơ → **Packages** → lần lượt `docso-backend`,
`docso-backend-hw`, `docso-web` → *Package settings* → **Change visibility → Public**. Rồi **Actions → deploy → Run
workflow**, nhập `v0.17.0`.

Muốn giữ image riêng tư: trên server chạy một lần `docker login ghcr.io -u <github-user>` với token chỉ có quyền
`read:packages`.

### 9.3 Phát hành, rollback

```bash
git tag v0.17.1 && git push origin v0.17.1     # build + triển khai tự động; theo dõi ở tab Actions
```

**Rollback:** Actions → `deploy` → *Run workflow* → nhập tag cũ. Không build lại, chỉ đổi image (1–2 phút). Trên
server cũng chạy tay được: `projectb-deploy v0.17.0`. Migration chỉ thêm (additive) nên phiên bản cũ chạy được trên
CSDL mới.

Sau khi dùng CI/CD, `/opt/projectb` đứng ở tag (detached HEAD): đừng sửa code hay `git pull` tay ở đó. Khi
`scripts/deploy.sh` thay đổi, sau lần triển khai đó chạy lại `sudo install -m 755 scripts/deploy.sh
/usr/local/bin/projectb-deploy`.

## 10. Vận hành hằng ngày

```bash
cd /opt/projectb
docker compose ps                                    # trạng thái
docker compose logs -f --tail 100 api worker         # log
docker compose exec backup sh /backup/backup.sh list # các bản sao lưu
docker compose up -d                                 # sau khi sửa .env (chỉ tạo lại container bị ảnh hưởng)
docker compose up -d --scale worker=2                # thêm worker OCR (~3–4 GB RAM mỗi worker)
df -h / && docker system df                          # dung lượng
```

Chưa cài CI/CD thì cập nhật bằng tay: sao lưu → `git pull` → `docker compose up -d --build` → `docker image prune -f`.

Dung lượng: mỗi phiên bản image backend vài GB. `projectb-deploy` tự xóa image `docso-*` của mọi phiên bản trừ bản đang chạy và bản mới (trước khi pull và sau khi lên được), nên trên đĩa chỉ còn tối đa hai phiên bản. `docker image prune` thường **không** xóa được các image này vì chúng vẫn còn tag.

## 11. Sự cố thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Gõ `http://ten-mien.vn` thì trang không phản hồi (không chuyển sang HTTPS) | Cổng 80 bị chặn ở firewall VM | Mở *Allow HTTP traffic* (mục 2.3); kiểm bằng `curl -sI http://ten-mien.vn` (phải ra 308) |
| Không mở được trang | DNS chưa trỏ đúng; chưa mở cổng 80/443; Caddy lỗi | `nslookup`; kiểm tra firewall VM; `sudo journalctl -u caddy -n 50` |
| Caddy không xin được chứng chỉ (`timeout`, `challenge failed`) | Cổng 80 bị chặn hoặc DNS sai | Mở *Allow HTTP traffic*, đợi DNS, `sudo systemctl reload caddy` |
| Đăng nhập báo "Origin không hợp lệ" | `ALLOWED_ORIGINS` sai (thiếu `https://`, có `/` cuối, thiếu `www`) | Sửa `.env` → `docker compose up -d` |
| Đăng nhập xong bị đẩy ra ngay | Truy cập bằng `http://` (cookie `Secure`) | Luôn dùng `https://` |
| Link trong email trỏ về `127.0.0.1` | `PUBLIC_BASE_URL` lặp hai dòng (dòng cuối thắng) | `grep -n "^PUBLIC_BASE_URL=" .env` → xóa dòng thừa |
| Quên mật khẩu báo không gửi được email | Chưa cấu hình `SMTP_*`, sai app password, hoặc tài khoản chưa có email | Kiểm tra `.env`, `docker compose logs api` |
| OCR không chạy, tài liệu treo "chờ xử lý" | Worker chưa sẵn sàng hoặc hết RAM | `docker compose logs worker`; nâng RAM / thêm swap |
| `deploy` trên GitHub lỗi ở bước pull | Image trên GHCR còn riêng tư | Mục 9.2 d |
| `deploy` lỗi "Permission denied (publickey)" | Khóa chưa đúng trong `authorized_keys`, hoặc OS Login đang bật | Mục 9.2 b |
| `deploy` lỗi "Host key verification failed" | `DEPLOY_KNOWN_HOSTS` sai hoặc server đổi khóa | Lấy lại dòng known_hosts trên server (mục 9.2), cập nhật secret |
| `deploy` lỗi `no space left on device` khi pull | Image các phiên bản cũ chiếm đĩa (script trước v0.25.1 chỉ `prune` image không tag) | `df -h /`, `docker image ls`; xóa image `docso-*` của bản không dùng (`docker image rm ...`), rồi chạy lại deploy. Từ v0.25.1 script tự dọn |
