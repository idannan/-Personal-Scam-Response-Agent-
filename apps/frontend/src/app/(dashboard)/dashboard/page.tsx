"use client";

import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Clock3,
  Inbox,
  Loader2,
  PlusCircle,
  RefreshCw,
} from "lucide-react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useReports, type DashboardStats } from "@/hooks/useReports";
import type { Report, ReportStatus } from "@/lib/api";
import { cn } from "@/lib/utils";

const STATUS_META: Readonly<
  Record<ReportStatus, { label: string; tone: NonNullable<BadgeProps["tone"]> }>
> = {
  submitted: { label: "Diajukan", tone: "blue" },
  processing: { label: "Diproses", tone: "blue" },
  investigating: { label: "Investigasi", tone: "blue" },
  awaiting_approval: { label: "Menunggu Persetujuan", tone: "amber" },
  completed: { label: "Selesai", tone: "green" },
  failed: { label: "Gagal", tone: "rose" },
};

interface StatCardItem {
  label: string;
  value: number;
  icon: React.ComponentType<{ className?: string }>;
  accent: string;
}

function statItems(stats: DashboardStats): StatCardItem[] {
  return [
    {
      label: "Total Laporan",
      value: stats.total,
      icon: ClipboardList,
      accent: "text-pulih-blue",
    },
    {
      label: "Laporan Diproses",
      value: stats.diproses,
      icon: Loader2,
      accent: "text-pulih-blue",
    },
    {
      label: "Menunggu Persetujuan",
      value: stats.menungguPersetujuan,
      icon: Clock3,
      accent: "text-risk-medium",
    },
    {
      label: "Laporan Selesai",
      value: stats.selesai,
      icon: CheckCircle2,
      accent: "text-risk-low",
    },
  ];
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function riskCell(score: number | null | undefined): React.JSX.Element {
  if (typeof score !== "number" || Number.isNaN(score)) {
    return <span className="text-xs text-pulih-muted">Belum dinilai</span>;
  }
  const tone: NonNullable<BadgeProps["tone"]> =
    score >= 61 ? "rose" : score >= 26 ? "amber" : score > 0 ? "green" : "unknown";
  return <Badge tone={tone}>{score}/100</Badge>;
}

function statusBadge(status: ReportStatus): React.JSX.Element {
  const meta = STATUS_META[status] ?? {
    label: status,
    tone: "unknown" as const,
  };
  return <Badge tone={meta.tone}>{meta.label}</Badge>;
}

function ReportRow({ report }: { report: Report }): React.JSX.Element {
  return (
    <tr className="border-b border-pulih-border/60 last:border-0 hover:bg-pulih-bg/60">
      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-pulih-blue">
        {report.ticket_number}
      </td>
      <td className="px-4 py-3">
        <p className="text-sm font-medium text-pulih-text">{report.title}</p>
        <p className="text-xs text-pulih-muted">{report.category || "Tanpa kategori"}</p>
      </td>
      <td className="whitespace-nowrap px-4 py-3 text-xs text-pulih-muted">
        {formatDate(report.created_at)}
      </td>
      <td className="whitespace-nowrap px-4 py-3">{statusBadge(report.status)}</td>
      <td className="whitespace-nowrap px-4 py-3">{riskCell(report.risk_score)}</td>
      <td className="whitespace-nowrap px-4 py-3 text-right">
        <Button variant="ghost" size="sm" asChild>
          <Link href={`/reports/${report.id}`}>Detail</Link>
        </Button>
      </td>
    </tr>
  );
}

function ReportMobileCard({ report }: { report: Report }): React.JSX.Element {
  return (
    <Card>
      <CardContent className="space-y-3 p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <p className="font-mono text-xs text-pulih-blue">{report.ticket_number}</p>
            <p className="text-sm font-semibold text-pulih-text">{report.title}</p>
          </div>
          {statusBadge(report.status)}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-pulih-border pt-3 text-xs text-pulih-muted">
          <span>{report.category || "Tanpa kategori"}</span>
          <span>{formatDate(report.created_at)}</span>
          {riskCell(report.risk_score)}
        </div>
        <Button variant="outline" size="sm" asChild className="w-full">
          <Link href={`/reports/${report.id}`}>Lihat Detail</Link>
        </Button>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage(): React.JSX.Element {
  const { reports, stats, isLoading, error, refresh } = useReports();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-pulih-text">Ringkasan Investigasi</h2>
          <p className="text-xs text-pulih-muted">
            Data langsung dari laporan Anda · diperbarui saat memuat ulang
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={refresh} disabled={isLoading}>
            <RefreshCw className={cn("h-4 w-4", isLoading && "animate-spin")} />
            Muat Ulang
          </Button>
          <Button size="sm" asChild>
            <Link href="/reports/new">
              <PlusCircle className="h-4 w-4" />
              Lapor Insiden
            </Link>
          </Button>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {statItems(stats).map(({ label, value, icon: Icon, accent }) => (
          <Card key={label}>
            <CardContent className="flex items-center justify-between p-4">
              <div>
                <p className="text-xs text-pulih-muted">{label}</p>
                <p className="mt-1 text-2xl font-bold tabular-nums text-pulih-text">
                  {value}
                </p>
              </div>
              <Icon className={cn("h-6 w-6", accent)} />
            </CardContent>
          </Card>
        ))}
      </div>

      {error ? (
        <Card className="border-risk-medium/40 bg-risk-mediumBg">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
            <p className="flex items-center gap-2 text-sm text-pulih-text">
              <AlertTriangle className="h-4 w-4 text-risk-medium" />
              {error}
            </p>
            <Button variant="outline" size="sm" onClick={refresh}>
              Coba Lagi
            </Button>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <div className="flex items-center justify-between border-b border-pulih-border px-5 py-4">
          <h3 className="text-sm font-semibold text-pulih-text">Daftar Laporan</h3>
          <span className="text-xs text-pulih-muted">
            {isLoading ? "Memuat..." : `${reports.length} laporan`}
          </span>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center gap-2 p-10 text-sm text-pulih-muted">
            <Loader2 className="h-4 w-4 animate-spin text-pulih-blue" />
            Memuat daftar laporan...
          </div>
        ) : reports.length === 0 ? (
          <div className="flex flex-col items-center gap-3 p-10 text-center">
            <Inbox className="h-8 w-8 text-pulih-muted" />
            <p className="text-sm font-medium text-pulih-text">
              Belum ada laporan yang ditampilkan
            </p>
            <p className="max-w-md text-xs text-pulih-muted">
              {error
                ? "Masuk dengan akun PULIH untuk melihat laporan Anda."
                : "Laporkan insiden pertama Anda untuk memulai investigasi agen."}
            </p>
            <Button size="sm" asChild>
              <Link href="/reports/new">Mulai Pelaporan Insiden</Link>
            </Button>
          </div>
        ) : (
          <>
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full text-left">
                <thead className="bg-pulih-bg/60 text-[11px] uppercase tracking-wider text-pulih-muted">
                  <tr>
                    <th className="px-4 py-3 font-medium">Nomor Tiket</th>
                    <th className="px-4 py-3 font-medium">Judul / Kategori</th>
                    <th className="px-4 py-3 font-medium">Tanggal</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium">Skor Risiko</th>
                    <th className="px-4 py-3 text-right font-medium">Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {reports.map((report) => (
                    <ReportRow key={report.id} report={report} />
                  ))}
                </tbody>
              </table>
            </div>
            <div className="space-y-3 p-4 md:hidden">
              {reports.map((report) => (
                <ReportMobileCard key={report.id} report={report} />
              ))}
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
