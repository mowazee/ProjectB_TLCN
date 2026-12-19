/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Cấu hình công khai (SDD mục 14: mọi VITE_* là public, không chứa secret). */
  readonly VITE_JOB_POLL_MS?: string;
  readonly VITE_MAX_UPLOAD_MB?: string;
}

/** v0.25: phiên bản hệ thống (vite.config.ts: tag phát hành hoặc version trong package.json). */
declare const __APP_VERSION__: string;

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
