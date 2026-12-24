import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  FileSearch,
  LockKeyhole,
  ShieldCheck,
  Workflow,
} from "lucide-react";

import { PulihLogo } from "@/components/brand/PulihLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const AGENT_STEPS = [
  {
    title: "Orchestrator",
    detail: "Mengurai laporan dan mengarahkan alur investigasi sesuai jenis bukti.",
    icon: Workflow,
  },
  {
    title: "Evidence & Verification",
    detail: "Mengekstrak teks dari gambar/dokumen lalu memeriksa reputasi URL, rekening, dan HP.",
    icon: FileSearch,
  },
  {
    title: "Risk Analysis",
    detail: "Menghitung skor 0–100 dengan bobot 70% bukti teknis dan indikator yang dapat diaudit.",
    icon: ShieldCheck,
  },
  {
    title: "Human Approval Gate",
    detail: "Tindakan eksternal berhenti menunggu persetujuan manusia sebelum dijalankan.",
    icon: CheckCircle2,
  },
] as const;

export default function Home(): React.JSX.Element {
  return (
    <main className="min-h-screen bg-pulih-bg text-pulih-text">
      <header className="border-b border-pulih-border bg-pulih-surface/60">
        <div className="mx-auto flex h-20 max-w-6xl items-center justify-between px-4 md:px-8">
          <PulihLogo priority />
          <div className="flex items-center gap-3">
            <Button variant="ghost" asChild className="hidden sm:inline-flex">
              <Link href="/dashboard">Dashboard</Link>
            </Button>
            <Button asChild>
              <Link href="/reports/new">
                Mulai Pelaporan Insiden
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
          </div>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-4 py-16 md:px-8 md:py-24">
        <div className="grid gap-10 lg:grid-cols-[1.2fr_0.8fr] lg:items-center">
          <div className="space-y-6">
            <Badge tone="blue">Agentic Digital Incident Response</Badge>
            <h1 className="text-balance text-3xl font-bold leading-tight tracking-tight md:text-5xl">
              Verifikasi insiden digital secara transparan, dengan manusia sebagai
              keputusan akhir.
            </h1>
            <p className="max-w-2xl text-base leading-relaxed text-pulih-muted md:text-lg">
              PULIH menggabungkan agen AI otonom, pemeriksaan reputasi faktual, dan
              Human-in-the-Loop Approval. Unggah bukti penipuan, lihat alasan skor
              risikonya, lalu setujui sendiri tindakan mitigasinya.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button size="lg" asChild>
                <Link href="/reports/new">
                  Mulai Pelaporan Insiden
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              <Button size="lg" variant="outline" asChild>
                <Link href="/dashboard">Lihat Dashboard</Link>
              </Button>
            </div>
          </div>

          <Card className="shadow-pulih-glow">
            <CardHeader className="border-b border-pulih-border">
              <CardTitle className="flex items-center gap-2 text-pulih-blue">
                <LockKeyhole className="h-4 w-4" />
                Privasi &amp; Otorisasi
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 pt-5 text-sm text-pulih-muted">
              <p>
                Data sensitif seperti NIK, nomor kartu, CVV, PIN, dan OTP disensor
                otomatis sebelum teks diproses model AI.
              </p>
              <div className="grid grid-cols-2 gap-3 border-t border-pulih-border pt-4">
                <div className="rounded-lg bg-pulih-bg p-3">
                  <p className="text-xs text-pulih-muted">Bobot bukti teknis</p>
                  <p className="text-2xl font-bold text-pulih-blue">70%</p>
                </div>
                <div className="rounded-lg bg-pulih-bg p-3">
                  <p className="text-xs text-pulih-muted">Aksi tanpa persetujuan</p>
                  <p className="text-2xl font-bold text-pulih-green">0</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </section>

      <section className="border-t border-pulih-border bg-pulih-surface/40">
        <div className="mx-auto max-w-6xl px-4 py-14 md:px-8">
          <div className="mb-8 space-y-2">
            <Badge tone="green">Cara Kerja</Badge>
            <h2 className="text-2xl font-bold md:text-3xl">
              Multi-Agent AI &amp; Human-in-the-Loop Approval
            </h2>
            <p className="max-w-2xl text-sm text-pulih-muted">
              Setiap tahap dapat ditelusuri: bukti technical lookup berbobot 70%,
              indikator teks maksimal 30%, dan tidak ada aksi eksternal sebelum
              disetujui pengguna.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {AGENT_STEPS.map(({ title, detail, icon: Icon }, index) => (
              <Card key={title}>
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between">
                    <Icon className="h-5 w-5 text-pulih-blue" />
                    <span className="font-mono text-xs text-pulih-muted">
                      0{index + 1}
                    </span>
                  </div>
                  <CardTitle className="pt-2">{title}</CardTitle>
                </CardHeader>
                <CardContent className="text-xs leading-relaxed text-pulih-muted">
                  {detail}
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-pulih-border bg-pulih-bg">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-6 text-xs text-pulih-muted sm:flex-row sm:items-center sm:justify-between md:px-8">
          <span>PULIH · Agentic Digital Incident Response Platform</span>
          <span>Deep Navy · Sky Blue · Emerald Mint</span>
        </div>
      </footer>
    </main>
  );
}
