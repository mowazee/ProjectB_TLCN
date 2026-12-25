"""Settings đọc từ biến môi trường / .env (Đặc tả đề tài v0.5 mục 4.10).

FEATURES_ENABLED là một nguồn sự thật cho cả backend (module nào được nạp) và React
(GET /api/auth/me trả danh sách features).
"""

from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

ALL_FEATURES = (
    "workflow",
    "highlight",
    "handwriting",
    "extraction",
    "classification",
    "versions",
    "borrowing",
    "notifications",
    "imports",
    "rollback",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    APP_ENV: str = "development"  # development | test | staging | production
    LOG_LEVEL: str = "INFO"
    APP_TIMEZONE: str = "Asia/Ho_Chi_Minh"

    # Cờ tính năng P2 (để trống = chỉ MVP)
    FEATURES_ENABLED: str = ""

    # Dữ liệu
    DATABASE_URL: str = "postgresql+psycopg://dms:dms_password@localhost:5432/dms"
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = ""  # trống = dùng REDIS_URL
    STORAGE_ROOT: Path = BACKEND_DIR / "storage"

    # Session / bảo mật (SDD mục 14)
    SESSION_BACKEND: str = "redis"  # redis | memory (memory chỉ cho dev/test, 1 tiến trình)
    SESSION_TTL_SECONDS: int = 8 * 3600
    SESSION_COOKIE_NAME: str = "dms_sid"
    # Trống = Secure khi staging/production. Đặt false CHỈ khi thử bản production qua http trong mạng nội bộ.
    SESSION_COOKIE_SECURE: bool | None = None
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000"
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_WINDOW_SECONDS: int = 900
    # v0.17: sai mật khẩu liên tiếp ACCOUNT_LOCK_THRESHOLD lần thì khóa tài khoản (mở bằng Admin hoặc quên mật khẩu)
    ACCOUNT_LOCK_THRESHOLD: int = 5
    PASSWORD_RESET_TTL_MINUTES: int = 30  # hiệu lực link khôi phục mật khẩu gửi qua email (dùng chung SMTP_*)
    PASSWORD_RESET_PER_HOUR: int = 3  # số email khôi phục tối đa mỗi tài khoản trong 1 giờ

    # Upload (D-01: chốt sau khi đo)
    MAX_UPLOAD_MB: int = 25
    MAX_PAGES: int = 100
    MAX_MERGE_FILES: int = 20  # FR-16 (v0.13): số file tối đa gộp thành một tài liệu
    # FR-15 (v0.13): tài liệu đi kèm - số file mỗi bộ, dung lượng mỗi file và tổng mỗi bộ
    MAX_ATTACHMENTS: int = 20
    MAX_ATTACHMENT_MB: int = 25
    MAX_GUIDE_MB: int = 100  # FR-21: tài liệu hướng dẫn sử dụng (PDF, Office, ảnh, video MP4)
    MAX_BUNDLE_MB: int = 200
    # FR-18 (v0.13): chia sẻ ra ngoài - SMTP (Gmail: smtp.gmail.com:587, app password), trống = tắt tính năng
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_STARTTLS: bool = True
    SMTP_SSL: bool = False
    # v0.17: khóa mã hóa bí mật lưu trong CSDL (mật khẩu SMTP do Admin đặt trong Cấu hình hệ thống), >= 24 ký tự.
    # Trống = Admin không đổi được cấu hình email trên giao diện (vẫn dùng SMTP_* ở trên).
    # Đổi khóa -> cấu hình đã lưu không giải mã được, hệ thống quay về SMTP_*; Admin nhập lại mật khẩu SMTP.
    SETTINGS_SECRET_KEY: str = ""
    PUBLIC_BASE_URL: str = "http://127.0.0.1:8080"  # địa chỉ người nhận mở link /s/<token>
    EXTERNAL_SHARE_MAX_HOURS: int = 24
    BORROW_MAX_DAYS: int = 90  # BUG-08: thời hạn một lần mượn hồ sơ bản cứng tối đa (tính cả ngày đầu và ngày cuối)
    SHARE_OTP_TTL_SECONDS: int = 600
    SHARE_OTP_MAX_FAILURES: int = 5
    SHARE_LOCK_SECONDS: int = 900
    SHARE_RATE_PER_MINUTE: int = 30
    MAX_IMAGE_PIXELS: int = 60_000_000

    # Xóa mềm (D-05)
    SOFT_DELETE_RETENTION_DAYS: int = 30
    # Beat lưu lịch trong container (/tmp) nên mỗi lần khởi động lại bộ đếm chạy lại từ đầu: chu kỳ ngắn (1 giờ) để
    # dọn thùng rác/audit/job vẫn chạy dù hệ thống được build lại thường xuyên. Các tác vụ đều idempotent.
    PURGE_INTERVAL_SECONDS: int = 3600
    # FR-14 (v0.13): giá trị mặc định ban đầu; Admin đổi trên giao diện (bảng system_settings)
    AUDIT_RETENTION_DAYS: int = 365

    # Job nền (FR-04, NFR-03)
    JOB_MAX_ATTEMPTS: int = 3
    JOB_RETRY_BACKOFF_SECONDS: int = 30
    JOB_STALE_SECONDS: int = 1800  # processing quá lâu (worker chết) -> nhận lại
    JOB_REQUEUE_AFTER_SECONDS: int = 600  # queued bị kẹt -> beat gửi lại
    REQUEUE_INTERVAL_SECONDS: int = 300

    # OCR
    # Chữ in (GUIDE 9): auto (vietocr nếu đã cài, không thì paddleocr) | vietocr (PaddleOCR dò dòng + VietOCR đọc,
    # cần requirements-hw.txt) | paddleocr. Đo 21/10/2026: vietocr đọc đúng dấu tiếng Việt, paddleocr (latin) bỏ mất
    # chữ có dấu chồng ("Việt" -> "Vit").
    OCR_ENGINE: str = "auto"
    # Model VietOCR cho chữ in: vgg_seq2seq (~8 s/trang CPU) | vgg_transformer (chính xác hơn ~1 điểm, ~25 s/trang)
    OCR_VIETOCR_CONFIG: str = "vgg_seq2seq"
    # vietocr chữ in: chia dòng dài hơn tỷ lệ rộng/cao này tại khoảng trắng giữa từ (0 = không chia). Model huấn luyện
    # trên đoạn chữ ngắn: dòng A4 (~25:1) không chia sẽ bị cụt đuôi.
    OCR_VIETOCR_MAX_RATIO: float = 12.0
    # P2-03: auto (vietocr nếu đã cài, không thì paddleocr-hw) | vietocr | paddleocr-hw (baseline)
    OCR_HW_ENGINE: str = "auto"
    OCR_HW_REC_MODEL: str = ""  # P2-03 paddleocr-hw: tên model nhận dạng (trống = mặc định theo ngôn ngữ)
    # P2-03 vietocr: model dò dòng cho chữ viết tay. Trống = dùng chung OCR_DET_MODEL của chữ in (nạp một lần, đo trên
    # văn bản scan nhanh hơn 2-4 lần và không kém bản server); đặt PP-OCRv5_server_det nếu chữ viết tay thật dò kém
    OCR_HW_DET_MODEL: str = ""
    VIETOCR_CONFIG: str = "vgg_transformer"  # P2-03 vietocr: cấu hình/weights VietOCR
    VIETOCR_CACHE_DIR: str = ""  # nơi lưu cấu hình + weights VietOCR (trống = ~/.cache/vietocr)
    # Nguồn dự phòng weights VietOCR khi vocr.vn lỗi (chứng chỉ hết hạn 06/12/2026): file đính kèm GitHub Release,
    # kiểm tra SHA-256 trước khi dùng. Trống = không dùng dự phòng.
    VIETOCR_MIRROR_URL: str = "https://github.com/mowazee/ProjectB_TLCN/releases/download/vietocr-models-v1"
    OCR_LANG: str = "vi"
    OCR_DEVICE: str = "cpu"
    OCR_RENDER_DPI: int = 200
    # v0.21: tự phát hiện và xoay thẳng trang scan nằm ngang / lộn ngược trước khi OCR (model hướng trang PaddleOCR)
    OCR_AUTO_ROTATE: bool = True
    OCR_ORIENTATION_MODEL: str = "PP-LCNet_x1_0_doc_ori"
    OCR_ORIENTATION_MIN_SCORE: float = 0.6
    # GUIDE 9 PA 2: ảnh trang hẹp hơn mức này (px) được phóng to tối đa 2 lần trước OCR (0 = tắt); 1600 ~ A4 200 DPI
    OCR_UPSCALE_MIN_WIDTH: int = 1600
    # Model PaddleOCR cho chữ in. Mặc định bản mobile: trên CPU nhanh hơn ~13 lần bản PP-OCRv6 medium (đo 21/10/2026
    # trên văn bản scan thật: ~3,5 s/trang so với ~50 s/trang) với nội dung tương đương. Để trống cả hai = dùng
    # model mặc định của PaddleOCR theo OCR_LANG (PP-OCRv6 medium).
    OCR_DET_MODEL: str = "PP-OCRv5_mobile_det"
    OCR_REC_MODEL: str = "latin_PP-OCRv5_mobile_rec"
    OCR_PRELOAD_ON_START: bool = True
    OCR_MODEL_SOURCE_CHECK: bool = False
    OCR_PREPROCESS_DENOISE: bool = False
    TEXT_LAYER_MIN_CHARS: int = 20
    # FR-04 (v0.9): trang PDF có lớp chữ vẫn OCR ảnh nhúng chiếm ít nhất tỷ lệ diện tích trang này và bên trong chưa
    # có chữ; tối đa OCR_IMAGE_MAX_REGIONS vùng mỗi trang (giới hạn thời gian xử lý)
    OCR_IMAGE_MIN_AREA: float = 0.02
    OCR_IMAGE_MAX_REGIONS: int = 8
    # Trang có confidence (0-100) dưới ngưỡng -> needs_review. Hiệu chỉnh theo NFR-08 (D-06)
    NEEDS_REVIEW_THRESHOLD: float = 85.0

    # P2-05 phân loại, P2-07 mượn hồ sơ, P2-08 bulk import
    # Xác suất (0-1) của gợi ý cao nhất phải đạt ngưỡng mới hiển thị (UC-22 2a). Hiệu chỉnh bằng
    # eval/classification_eval.py trên tập mẫu thật.
    CLASSIFY_MIN_SCORE: float = 0.3
    CLASSIFY_MAX_TRAINING_DOCS: int = 300
    BORROW_REMIND_INTERVAL_SECONDS: int = 24 * 3600
    # FR-19 (SDD v0.14): hiệu lực tài liệu - chu kỳ beat chuyển hết hạn/nhắc và số ngày nhắc trước
    VALIDITY_CHECK_INTERVAL_SECONDS: int = 3600
    VALIDITY_REMIND_DAYS: int = 7
    # FR-20 (SDD v0.14): số tài liệu tối đa mỗi lần duyệt/xuất bản/từ chối hàng loạt
    BULK_REVIEW_MAX: int = 20
    # Hàng đợi xử lý chỉ lưu 30 ngày (job đã kết thúc; giữ job mới nhất của mỗi tài liệu và loại job)
    JOB_RETENTION_DAYS: int = 30
    # v0.21: nhật ký tài liệu đã xóa vĩnh viễn khỏi thùng rác (mặc định; Admin đổi trong Cấu hình hệ thống, 1-3650)
    TRASH_LOG_RETENTION_DAYS: int = 30
    # v0.25: thông báo đã đọc tạo quá số ngày này thì tự xóa (mặc định; Admin đổi trong Cấu hình hệ thống, 7-365)
    NOTIFICATION_RETENTION_DAYS: int = 90
    IMPORT_MAX_FILES: int = 200
    IMPORT_MAX_TOTAL_MB: int = 500  # tổng dung lượng sau giải nén
    IMPORT_MAX_ZIP_RATIO: int = 100  # chặn zip bomb: tỉ lệ nén tối đa mỗi file

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        if self.is_production and self.SESSION_BACKEND != "redis":
            raise ValueError("Production bắt buộc SESSION_BACKEND=redis (ADR-AUTH-003)")
        unknown = self.enabled_features - set(ALL_FEATURES)
        if unknown:
            raise ValueError(f"FEATURES_ENABLED có cờ không hợp lệ: {sorted(unknown)}")
        return self

    @property
    def enabled_features(self) -> frozenset[str]:
        return frozenset(f.strip() for f in self.FEATURES_ENABLED.split(",") if f.strip())

    @property
    def is_production(self) -> bool:
        return self.APP_ENV in {"staging", "production"}

    @property
    def cookie_secure(self) -> bool:
        return self.is_production if self.SESSION_COOKIE_SECURE is None else self.SESSION_COOKIE_SECURE

    @property
    def broker_url(self) -> str:
        return self.CELERY_BROKER_URL or self.REDIS_URL

    @property
    def broker_transport_options(self) -> dict[str, object]:
        """Redis broker + acks_late: message chưa ack được giao lại sau visibility_timeout. Phải lớn hơn
        thời gian job dài nhất (JOB_STALE_SECONDS) + backoff retry, nếu không job dài bị chạy trùng."""
        if not self.broker_url.startswith(("redis://", "rediss://")):
            return {}
        return {
            "visibility_timeout": max(2 * self.JOB_STALE_SECONDS, 3600),
            "socket_connect_timeout": 3,
            "socket_timeout": 10,
            "health_check_interval": 30,
        }

    @property
    def allowed_origin_set(self) -> frozenset[str]:
        return frozenset(o.strip().rstrip("/") for o in self.ALLOWED_ORIGINS.split(",") if o.strip())

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.APP_TIMEZONE)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
