"use client";

import { useCallback, useEffect, useState } from "react";

import { fetchReports, type Report, type ReportStatus } from "@/lib/api";

export interface DashboardStats {
  total: number;
  diproses: number;
  menungguPersetujuan: number;
  selesai: number;
}

export interface UseReportsResult {
  reports: Report[];
  stats: DashboardStats;
  isLoading: boolean;
  error: string | null;
  refresh: () => void;
}

export function deriveStats(reports: readonly Report[]): DashboardStats {
  const inProgress: ReadonlySet<ReportStatus> = new Set<ReportStatus>([
    "submitted",
    "processing",
    "investigating",
  ]);
  return {
    total: reports.length,
    diproses: reports.filter((report) => inProgress.has(report.status)).length,
    menungguPersetujuan: reports.filter(
      (report) => report.status === "awaiting_approval"
    ).length,
    selesai: reports.filter((report) => report.status === "completed").length,
  };
}

export function useReports(): UseReportsResult {
  const [reports, setReports] = useState<Report[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState<number>(0);

  const refresh = useCallback((): void => setNonce((value) => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setError(null);

    fetchReports(controller.signal)
      .then((items) => {
        if (!controller.signal.aborted) {
          setReports(items);
        }
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setReports([]);
        setError(cause instanceof Error ? cause.message : "Gagal memuat laporan.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoading(false);
      });

    return () => controller.abort();
  }, [nonce]);

  return {
    reports,
    stats: deriveStats(reports),
    isLoading,
    error,
    refresh,
  };
}
