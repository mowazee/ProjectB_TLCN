import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import {
  CalendarClock,
  CircleCheck,
  CircleX,
  Clock3,
  FileStack,
  FileText,
  Gauge,
  LayoutDashboard,
  LoaderCircle,
  ScanText,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import { Bar } from "react-chartjs-2";
import { Link } from "react-router";

import { api } from "@/shared/api/client";
import type { Dashboard } from "@/shared/api/types";
import { EmptyState, ErrorBox, Loading, PageHeader } from "@/shared/components/ui";
import { JOB_STATUS_LABELS, formatConfidence } from "@/shared/lib/format";
import { useSlots } from "@/shared/slots";
import { cssVar, useTheme } from "@/shared/theme";

import s from "./dashboard.module.css";
import {
  defaultPeriod,
  periodLabel,
  periodProblem,
  periodRange,
  withPeriod,
  type Period,
} from "@/shared/components/period/period";
import { PeriodFilter } from "@/shared/components/period/PeriodFilter";

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip);

/** Trạng thái job: màu trạng thái chuẩn (giống nhau ở hai chế độ), luôn kèm icon + nhãn. "Đang chờ" cố ý
 *  là xám trung tính; "Đang xử lý" dùng màu chuỗi dữ liệu theo chế độ sáng/tối. */
const JOB_STATES: { key: string; icon: LucideIcon; color: string }[] = [
  { key: "completed", icon: CircleCheck, color: "#0ca30c" },
  { key: "processing", icon: LoaderCircle, color: "var(--chart-series-1)" },
  { key: "queued", icon: Clock3, color: "#94a3b8" },
  { key: "failed", icon: CircleX, color: "#d03b3b" },
];

type Tone = "blue" | "violet" | "teal" | "amber" | "red" | "slate";

function Stat({
  label,
  value,
  icon: Icon,
  tone,
  to,
  hint,
  note,
}: {
  label: string;
  value: number | string;
  icon: LucideIcon;
  tone: Tone;
  to?: string;
  hint?: string;
  /** Dòng giải thích hiện ngay trên thẻ (hint chỉ hiện khi rê chuột). */
  note?: string;
}) {
  const body = (
    <>
      <span className={`${s.icon} ${s[tone]}`}>
        <Icon size={20} aria-hidden />
      </span>
      <div>
        <div className={s.value}>{value}</div>
        <div className={s.label} title={hint}>
          {label}
        </div>
        {note && <div className={s.note}>{note}</div>}
      </div>
    </>
  );
  return to ? (
    <Link to={to} className={`card ${s.stat} ${s.link}`}>
      {body}
    </Link>
  ) : (
    <div className={`card ${s.stat}`}>{body}</div>
  );
}

/** UC-07 (FR-08): số liệu theo phạm vi quyền; dữ liệu rỗng hiển thị 0; confidence KHÔNG gọi là accuracy. */
export function DashboardPage() {
  const { dashboardCards } = useSlots();
  const { theme } = useTheme(); // đổi chế độ -> vẽ lại biểu đồ với màu của chế độ mới
  // v0.18: lọc theo ngày tải lên; v1.1.0: luôn mở ở Tất cả, không nhớ lựa chọn lần trước
  const [period, changePeriod] = useState<Period>(defaultPeriod);
  const range = periodRange(period);
  const badRange = !!periodProblem(period); // v0.23: cả năm ngoài khoảng 2000 đến nay (vd. 0026 khi đang gõ)
  const stats = useQuery({
    queryKey: ["dashboard", range.date_from ?? "", range.date_to ?? ""],
    queryFn: () => api<Dashboard>("/api/dashboard", { query: range }),
    refetchInterval: 30_000,
    placeholderData: (previous) => previous, // đổi khoảng thời gian: giữ số cũ tới khi có số mới, không nháy trang
    enabled: !badRange,
  });
  if (stats.isPending && !badRange) return <Loading />;
  if (stats.error) return <ErrorBox error={stats.error} />;
  // BUG-18: khoảng thời gian sai thì không hiện số liệu cũ (của khoảng khác) dưới tiêu đề của khoảng sai
  if (!stats.data || badRange) {
    return (
      <div className="stack">
        <PageHeader title="Tổng quan" subtitle="Số liệu trong phạm vi tài liệu bạn được xem" icon={LayoutDashboard} />
        <PeriodFilter value={period} onChange={changePeriod} />
        {badRange && (
          <EmptyState>
            Chưa hiện số liệu vì khoảng thời gian chưa hợp lệ. Chọn lại ngày, hoặc chọn Tất cả để xem toàn bộ số liệu.
          </EmptyState>
        )}
      </div>
    );
  }
  const d = stats.data;
  const label = periodLabel(period);
  const jobCount = (key: string) => d.by_job_status.find((x) => x.label === key)?.count ?? 0;
  const jobTotal = JOB_STATES.reduce((n, j) => n + jobCount(j.key), 0);
  const extras = dashboardCards.filter((c) => c.key in d.extras);
  // Một chuỗi số liệu -> một màu (slot 1); lưới/trục nhạt để dữ liệu nổi lên. Chart.js không đọc var(--x).
  const chart = {
    series: cssVar("--chart-series-1"),
    seriesHover: cssVar("--chart-series-1-hover"),
    grid: cssVar("--chart-grid"),
    ink: cssVar("--chart-ink"),
    inkMuted: cssVar("--chart-ink-muted"),
    tooltipBg: cssVar("--chart-tooltip-bg"),
    tooltipFg: cssVar("--chart-tooltip-fg"),
  };

  return (
    <div className="stack">
      <PageHeader
        title="Tổng quan"
        subtitle={
          label
            ? `Tài liệu tải lên ${label}, trong phạm vi bạn được xem`
            : "Số liệu trong phạm vi tài liệu bạn được xem"
        }
        icon={LayoutDashboard}
      />
      <PeriodFilter value={period} onChange={changePeriod} />

      <section>
        <h2 className={s.groupTitle}>Tài liệu và trang</h2>
        <div className={s.grid}>
          <Stat
            label="Tài liệu"
            value={d.documents}
            icon={FileText}
            tone="blue"
            to={withPeriod("/documents", period)}
          />
          <Stat label="Trang" value={d.pages} icon={FileStack} tone="violet" />
          <Stat label="Trang đã OCR" value={d.pages_ocr_done} icon={ScanText} tone="teal" />
          <Stat
            label="Trang cần xem lại"
            value={d.pages_needs_review}
            icon={TriangleAlert}
            tone={d.pages_needs_review > 0 ? "amber" : "slate"}
            to={withPeriod("/documents?status=needs_review", period)}
          />
        </div>
      </section>

      <section>
        <h2 className={s.groupTitle}>Xử lý OCR</h2>
        <div className={s.grid}>
          <Stat label="Job hoàn tất" value={d.jobs_completed} icon={CircleCheck} tone="teal" />
          <Stat
            label="Job lỗi"
            value={d.jobs_failed}
            icon={CircleX}
            tone={d.jobs_failed > 0 ? "red" : "slate"}
            to={withPeriod("/documents?status=failed", period)}
          />
          <Stat label="Job đang chạy" value={d.jobs_in_progress} icon={LoaderCircle} tone="blue" />
          <Stat
            label="Điểm tin cậy TB (confidence)"
            value={formatConfidence(d.avg_confidence)}
            icon={Gauge}
            tone="slate"
            hint="Điểm model OCR tự đánh giá (0-100) trên các trang đọc từ ảnh, không phải độ chính xác thực nghiệm"
            note={
              d.avg_confidence === null
                ? "Chưa có trang OCR từ ảnh. PDF có sẵn chữ được đọc trực tiếp nên không có điểm."
                : undefined
            }
          />
        </div>
      </section>

      <section>
        <h2 className={s.groupTitle} title="Việc đang tồn đọng lúc này - không lọc theo khoảng thời gian">
          Quy trình (hiện tại)
        </h2>
        <div className={s.grid}>
          {/* v1.2.0 (FR-19): period=all vì số đếm không theo khoảng thời gian đang chọn */}
          <Stat
            label="Tài liệu sắp hết hiệu lực"
            value={d.documents_expiring}
            icon={CalendarClock}
            tone={d.documents_expiring > 0 ? "amber" : "slate"}
            to="/documents?validity=expiring&period=all"
          />
          {extras.map((c) => (
            <Stat
              key={c.key}
              label={c.label}
              value={d.extras[c.key] ?? 0}
              icon={c.icon ?? FileText}
              tone="violet"
              to={c.to}
            />
          ))}
        </div>
      </section>

      <div className={s.charts}>
        <div className="card">
          <h2>Tài liệu theo danh mục</h2>
          {d.by_category.length ? (
            <div className={s.chartBox} style={{ height: Math.max(160, d.by_category.length * 44) }}>
              <Bar
                key={theme}
                data={{
                  labels: d.by_category.map((x) => x.label),
                  datasets: [
                    {
                      label: "Tài liệu",
                      data: d.by_category.map((x) => x.count),
                      backgroundColor: chart.series,
                      hoverBackgroundColor: chart.seriesHover,
                      borderRadius: 4,
                      borderSkipped: "start",
                      maxBarThickness: 22,
                    },
                  ],
                }}
                options={{
                  indexAxis: "y",
                  maintainAspectRatio: false,
                  plugins: {
                    legend: { display: false },
                    tooltip: {
                      backgroundColor: chart.tooltipBg,
                      titleColor: chart.tooltipFg,
                      bodyColor: chart.tooltipFg,
                      padding: 10,
                      cornerRadius: 8,
                      displayColors: false,
                      callbacks: { label: (c) => `${c.parsed.x} tài liệu` },
                    },
                  },
                  scales: {
                    x: {
                      beginAtZero: true,
                      ticks: { precision: 0, color: chart.inkMuted },
                      grid: { color: chart.grid },
                      border: { display: false },
                    },
                    y: { ticks: { color: chart.ink }, grid: { display: false }, border: { display: false } },
                  },
                }}
              />
            </div>
          ) : (
            <EmptyState icon={FileText}>Chưa có dữ liệu (0 tài liệu).</EmptyState>
          )}
        </div>
        <div className="card">
          <h2>Trạng thái job OCR</h2>
          {jobTotal > 0 ? (
            <ul className={s.states}>
              {JOB_STATES.map(({ key, icon: Icon, color }) => {
                const n = jobCount(key);
                const pct = Math.round((n / jobTotal) * 100);
                return (
                  <li key={key}>
                    <Icon size={18} style={{ color }} aria-hidden />
                    <span className={s.stateLabel}>{JOB_STATUS_LABELS[key] ?? key}</span>
                    <span className={s.stateCount}>
                      {n} <small>({pct}%)</small>
                    </span>
                    <span className={s.track} aria-hidden>
                      <span style={{ width: `${pct}%`, background: color }} />
                    </span>
                  </li>
                );
              })}
            </ul>
          ) : (
            <EmptyState icon={ScanText}>Chưa có job nào (0).</EmptyState>
          )}
        </div>
      </div>
    </div>
  );
}
