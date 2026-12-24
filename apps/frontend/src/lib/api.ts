export type ReportStatus =
  | "submitted"
  | "processing"
  | "investigating"
  | "awaiting_approval"
  | "completed"
  | "failed";

export interface Report {
  id: string;
  ticket_number: string;
  user_id: string;
  title: string;
  category: string;
  description: string | null;
  incident_date: string | null;
  status: ReportStatus;
  version: string;
  created_at: string;
  updated_at: string;
  /** Optional until the backend exposes the persisted risk assessment. */
  risk_score?: number | null;
}

export interface ReportsResponse {
  status: string;
  data: Report[];
  meta?: {
    current_page: number;
    per_page: number;
    total: number;
  };
}

export const TOKEN_STORAGE_KEY = "pulih_token";

function apiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000").replace(
    /\/$/,
    ""
  );
}

function readToken(): string | null {
  if (typeof window === "undefined") return null;
  const token = window.localStorage.getItem(TOKEN_STORAGE_KEY);
  return token?.trim() ? token.trim() : null;
}

export async function fetchReports(signal?: AbortSignal): Promise<Report[]> {
  const token = readToken();
  if (!token) {
    throw new Error("Sesi login belum tersedia. Masuk untuk melihat laporan.");
  }

  const response = await fetch(`${apiBaseUrl()}/api/v1/reports?per_page=100`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
    },
    cache: "no-store",
    signal,
  });

  if (response.status === 401 || response.status === 403) {
    throw new Error("Sesi tidak valid atau tidak memiliki akses. Silakan masuk ulang.");
  }
  if (!response.ok) {
    throw new Error(`Gagal memuat laporan (HTTP ${response.status}).`);
  }

  const payload: unknown = await response.json();
  if (
    typeof payload !== "object" ||
    payload === null ||
    !Array.isArray((payload as ReportsResponse).data)
  ) {
    throw new Error("Format respons laporan tidak dikenali.");
  }

  return (payload as ReportsResponse).data;
}
