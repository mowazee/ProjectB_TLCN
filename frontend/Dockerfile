# Build bundle React rồi phục vụ bằng Nginx (kèm reverse proxy /api). Build từ thư mục gốc repo:
#   docker build -f frontend/Dockerfile -t docso-web .
FROM node:24-alpine AS build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
COPY docs/openapi.json /src/docs/openapi.json
# v0.25: phiên bản hiện trên giao diện = tag phát hành (release.yml truyền APP_VERSION); bỏ trống thì lấy package.json
ARG APP_VERSION=""
RUN APP_VERSION="$APP_VERSION" npm run gen:api && APP_VERSION="$APP_VERSION" npm run build

# Nginx chạy bằng người dùng thường (uid 101), nghe 8080 trong container - không chạy root (Trivy AVD-DS-0002)
FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY infra/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/frontend/dist /usr/share/nginx/html
# Ghi rõ người dùng không phải root (uid 101 = nginx của image unprivileged)
USER 101
EXPOSE 8080
# 127.0.0.1 chứ không phải localhost: trong Alpine localhost ra ::1 (IPv6) mà Nginx chỉ nghe IPv4
HEALTHCHECK --interval=30s --timeout=5s CMD wget -qO- http://127.0.0.1:8080/ >/dev/null || exit 1
