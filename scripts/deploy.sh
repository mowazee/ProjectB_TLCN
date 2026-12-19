#!/usr/bin/env bash
# Triển khai một phiên bản đã phát hành lên server (GUIDE 6.6): image lấy từ GHCR theo tag, không build tại chỗ.
#
#   projectb-deploy v0.17.0        # chạy tay trên server
#   ssh deploy-key@server v0.17.0  # GitHub Actions (deploy.yml): khóa SSH bị ép chạy đúng script này (command=...)
#
# Các bước: sao lưu -> chuyển code (compose.yaml, infra/) về đúng tag -> đặt IMAGE_PREFIX/IMAGE_TAG trong .env ->
# pull image -> up -d -> chờ /health. Lỗi ở bước nào sau khi đã đổi phiên bản thì tự quay về phiên bản trước.
# Migration chỉ thêm (additive) nên phiên bản cũ vẫn chạy được trên CSDL mới.
#
# Cài một lần: sudo install -m 755 scripts/deploy.sh /usr/local/bin/projectb-deploy
# (cài ra ngoài repo: lệnh git checkout trong script không đổi chính file đang chạy).
set -Eeuo pipefail

APP_DIR="${APP_DIR:-/opt/projectb}"
IMAGE_PREFIX="${IMAGE_PREFIX:-ghcr.io/mowazee/}"
HEALTH_TRIES="${HEALTH_TRIES:-60}" # x 5 giây

log() { printf '[deploy %s] %s\n' "$(date '+%F %T')" "$*"; }
die() {
  log "LỖI: $*"
  exit 1
}

set_env() { # set_env KEY VALUE: thay dòng KEY=... trong .env, chưa có thì thêm
  if grep -q "^$1=" .env; then
    sed -i "s|^$1=.*|$1=$2|" .env
  else
    printf '%s=%s\n' "$1" "$2" >>.env
  fi
}

healthy() {
  local port
  port="$(grep -E '^WEB_PORT=' .env | cut -d= -f2)"
  for _ in $(seq "$HEALTH_TRIES"); do
    if curl -fsS "http://127.0.0.1:${port:-8080}/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 5
  done
  return 1
}

free_space() { # free_space TAG...: xóa image của hệ thống (IMAGE_PREFIX/docso-*) thuộc phiên bản khác các TAG được giữ.
  # "docker image prune" chỉ xóa image không còn tag, nên image của các bản cũ (mỗi bản backend vài GB) vẫn tích dần
  # đến khi hết đĩa. Image đang được container dùng thì docker từ chối xóa - bỏ qua lỗi đó.
  local ref keep skip
  docker image ls --format '{{.Repository}}:{{.Tag}}' | grep -F "${IMAGE_PREFIX}docso-" | while read -r ref; do
    skip=0
    for keep in "$@"; do
      [[ -n "$keep" && "${ref##*:}" == "$keep" ]] && skip=1
    done
    [[ $skip -eq 1 ]] || docker image rm "$ref" >/dev/null 2>&1 || true
  done
  docker image prune -f >/dev/null || true
  docker builder prune -f >/dev/null 2>&1 || true
}

switch_to() { # switch_to TAG: code + image của TAG, chạy lại các service
  # Gọi trong "if" nên set -e không có tác dụng ở đây: mỗi lệnh tự trả lỗi.
  git fetch --quiet --force --tags origin || return 1
  git -c advice.detachedHead=false checkout --quiet --detach "refs/tags/$1" || return 1
  set_env IMAGE_PREFIX "$IMAGE_PREFIX" || return 1
  set_env IMAGE_TAG "$1" || return 1
  docker compose pull --quiet || return 1
  docker compose up -d --no-build --remove-orphans || return 1
}

main() {
  # Tag từ tham số, hoặc từ lệnh SSH gốc khi khóa bị ép chạy script này. Chỉ nhận đúng dạng vX.Y.Z.
  local tag="${1:-${SSH_ORIGINAL_COMMAND:-}}"
  [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "tag phải có dạng vX.Y.Z (nhận: '${tag}')"

  cd "$APP_DIR" || die "không có thư mục $APP_DIR"
  [[ -f .env ]] || die "thiếu $APP_DIR/.env"
  exec 9>/tmp/projectb-deploy.lock
  flock -n 9 || die "đang có một lần triển khai khác chạy"
  [[ -z "$(git status --porcelain --untracked-files=no)" ]] || die "repo trên server có thay đổi chưa commit (git status)"

  local prev
  prev="$(grep -E '^IMAGE_TAG=v' .env | cut -d= -f2 || true)"
  if [[ "$prev" == "$tag" ]]; then
    log "Đang chạy $tag - chỉ pull và khởi động lại"
  fi
  log "Triển khai $tag (đang chạy: ${prev:-bản build tại chỗ})"

  log "1/4 Sao lưu trước khi đổi phiên bản"
  docker compose exec -T backup sh /backup/backup.sh run || die "sao lưu thất bại - dừng, chưa đổi gì"

  log "Dọn image phiên bản cũ (giữ ${prev:-không có} để quay về); đĩa trống: $(df -h --output=avail / | tail -1 | tr -d ' ')"
  free_space "$prev" "$tag"

  log "2/4 Chuyển code và image sang $tag"
  if switch_to "$tag" && log "3/4 Chờ hệ thống sẵn sàng" && healthy; then
    log "4/4 Dọn image cũ (giữ $tag và ${prev:-không có})"
    free_space "$prev" "$tag"
    log "XONG: $tag đang chạy"
    return 0
  fi

  log "Phiên bản $tag không chạy được"
  if [[ -n "$prev" && "$prev" != "$tag" ]]; then
    log "Quay về $prev"
    if switch_to "$prev" && healthy; then
      die "đã quay về $prev; xem log: docker compose logs --tail 200 api migrate"
    fi
    die "quay về $prev cũng lỗi - cần xử lý tay (GUIDE 6.4, 6.6)"
  fi
  die "không có phiên bản trước để quay về - xem: docker compose logs --tail 200 api migrate"
}

# Gọi main ở dòng cuối: bash đọc hết hàm trước khi chạy.
main "$@"
