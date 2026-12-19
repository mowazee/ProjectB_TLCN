/**
 * UI registry (Đặc tả đề tài v0.5 mục 4.3, 4.6): danh sách manifest; feature P2/P3 chỉ thêm MỘT dòng.
 * Manifest có `feature` chỉ bật khi cờ nằm trong session.features (GET /api/auth/me).
 */
import { accountManifest } from "@/features/account";
import { adminManifest } from "@/features/admin";
import { borrowingManifest } from "@/features/borrowing";
import { classificationManifest } from "@/features/classification";
import { dashboardManifest } from "@/features/dashboard";
import { documentsManifest } from "@/features/documents";
import { extractionManifest } from "@/features/extraction";
import { guideManifest } from "@/features/guide";
import { handwritingManifest } from "@/features/handwriting";
import { highlightManifest } from "@/features/highlight";
import { importsManifest } from "@/features/imports";
import { jobsManifest } from "@/features/jobs";
import { notificationsManifest } from "@/features/notifications";
import { ocrManifest } from "@/features/ocr";
import { rollbackManifest } from "@/features/rollback";
import { searchManifest } from "@/features/search";
import { versionsManifest } from "@/features/versions";
import { workflowManifest } from "@/features/workflow";
import { EMPTY_SLOTS, type Slots } from "@/shared/slots";
import type { FeatureManifest, NavItem } from "@/shared/types/feature";

export type { FeatureManifest } from "@/shared/types/feature";

export const manifests: FeatureManifest[] = [
  dashboardManifest,
  documentsManifest,
  ocrManifest,
  searchManifest,
  adminManifest, // lõi MVP
  accountManifest, // FR-09 (v0.7)
  jobsManifest, // FR-11 (v0.7)
  guideManifest, // Hướng dẫn sử dụng (v0.14)
  workflowManifest, // P2-01
  highlightManifest, // P2-02
  handwritingManifest, // P2-03
  extractionManifest, // P2-04
  classificationManifest, // P2-05
  versionsManifest, // P2-06
  borrowingManifest, // P2-07
  notificationsManifest, // P2-07
  importsManifest, // P2-08
  rollbackManifest, // P2-09
];

export function enabledManifests(features: readonly string[], all: FeatureManifest[] = manifests): FeatureManifest[] {
  return all.filter((m) => !m.feature || features.includes(m.feature));
}

export function collectSlots(enabled: FeatureManifest[]): Slots {
  const slots: Slots = {
    documentTabs: [],
    documentActions: [],
    pageOverlays: [],
    editorTools: [],
    auditRowActions: [],
    headerItems: [],
    uploadFields: [],
    dashboardCards: [],
  };
  for (const m of enabled) {
    for (const key of Object.keys(EMPTY_SLOTS) as (keyof Slots)[]) {
      const items = m[key];
      if (items) (slots[key] as unknown[]).push(...items);
    }
  }
  return slots;
}

export function navItems(enabled: FeatureManifest[], hasRole: (...roles: string[]) => boolean): NavItem[] {
  return enabled
    .flatMap((m) => m.nav ?? [])
    .filter((n) => !n.roles || hasRole(...n.roles))
    .sort((a, b) => (a.order ?? 50) - (b.order ?? 50));
}

/** v0.23: vai trò cần có cho từng route, suy từ mục menu có `roles` khớp tiền tố dài nhất (vd. "reviews" theo menu
 *  "/reviews", "imports/:jobId" theo "/imports"). Route không thuộc menu có vai trò thì không giới hạn (undefined). */
export function routeRoles(enabled: FeatureManifest[], path: string | undefined): string[] | undefined {
  if (!path) return undefined;
  const full = path.startsWith("/") ? path : `/${path}`;
  const match = enabled
    .flatMap((m) => m.nav ?? [])
    .filter((n) => full === n.to || full.startsWith(`${n.to}/`))
    .sort((a, b) => b.to.length - a.to.length)[0];
  return match?.roles;
}

/** Mục menu đang mở: tiền tố dài nhất của đường dẫn (/documents/trash sáng "Thùng rác", không sáng cả "Tài liệu"). */
export function activeNavTo(nav: NavItem[], pathname: string): string | undefined {
  return nav
    .map((n) => n.to)
    .filter((to) => (to === "/" ? pathname === "/" : pathname === to || pathname.startsWith(`${to}/`)))
    .sort((a, b) => b.length - a.length)[0];
}
