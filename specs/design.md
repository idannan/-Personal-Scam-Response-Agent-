FRONTEND DESIGN DOCUMENT (design.md) - BRANDING PULIH.PNG ALIGNED

Nama Produk: PULIH (Agentic Digital Incident Response Platform)Versi: 3.0 (Aligned with Official pulih.png Brand Assets & Dual Layout Mobile/Desktop)Tanggal: 24 Desember 2026Status: Approved for UI/UX & Frontend DevelopmentTech Stack: Next.js 14 (App Router), TypeScript, Tailwind CSS, Shadcn UI, Framer Motion, Lucide React

1. BRANDING & IDENTITAS VISUAL (pulih.png)

1.1 Analisis & Interpretasi Visual Logo (pulih.png)

Logo resmi PULIH (pulih.png) menjadi fondasi utama dari seluruh sistem antarmuka (Design System). Logo ini menggabungkan 3 komponen kunci:

Elemen Perisai Biru (#37A1D9): Garis perisai bernuansa Sky/Cyan Blue berbentuk sirkuit geometris melambangkan Multi-Agent AI Engine yang tangguh, aman, dan bekerja melakukan investigasi siber secara terstruktur.

Elemen Centang Emerald Mint (#30A479): Tanda centang verifikasi berwarna Emerald Mint yang memotong perisai melambangkan Human-in-the-Loop (HITL) Approval—otoritas manusia yang memverifikasi dan menyetujui tindakan akhir hingga kondisi kembali aman (PULIH).

Latar Belakang Deep Navy (#0E152D): Latar belakang Midnight Navy memberikan kesan otoritatif, profesional, aman, dan melindungi privasi pengguna.

Tipografi Brand: Tulisan "PULIH" berhuruf kapitel tebal dengan warna Emerald Mint (#30A479), memberikan aksen bersih, modern, dan mudah dikenali.

1.2 Sistem Warna & Tokens (tailwind.config.ts)

// Konfigurasi Warna Tailwind CSS disesuaikan dengan pulih.png
module.exports = {
  theme: {
    extend: {
      colors: {
        pulih: {
          bg: '#0E152D',          // Deep Midnight Navy (Latar Utama)
          surface: '#16203B',     // Card Surface / Container
          border: '#233154',      // Card Border & Divider
          blue: '#37A1D9',        // Primary AI Blue (Perisai Agent Engine)
          blueHover: '#2B8FC6',
          green: '#30A479',       // Primary Brand Green (HITL Checkmark & Text PULIH)
          greenHover: '#268C66',
          text: '#F8FAFC',        // Slate 50 (Teks Utama)
          muted: '#94A3B8',       // Slate 400 (Teks Sekunder)
        },
        risk: {
          low: '#30A479',         // Emerald Green (Aman / Approved)
          lowBg: 'rgba(48, 164, 121, 0.12)',
          medium: '#F59E0B',      // Amber Gold (Perlu Waspada)
          mediumBg: 'rgba(245, 158, 11, 0.12)',
          high: '#F43F5E',        // Crimson Rose (Risiko Tinggi / Scam)
          highBg: 'rgba(244, 63, 94, 0.15)',
          unknown: '#64748B',     // Slate Gray (Belum Ditentukan)
          unknownBg: 'rgba(100, 116, 139, 0.12)',
        }
      }
    }
  }
}

2. STRUKTUR DIREKTORI & MODUL LAYOUT (src/)

src/
├── app/
│   ├── (auth)/
│   │   ├── login/page.tsx                # Layout Login (#0E152D Background)
│   │   └── register/page.tsx             # Layout Registrasi
│   ├── (dashboard)/
│   │   ├── layout.tsx                    # Adaptive Shell: Sidebar + Header + Mobile Bottom Nav
│   │   ├── dashboard/page.tsx            # Dashboard Utama (Grid Stat Cards & Recent Activity)
│   │   ├── reports/
│   │   │   ├── page.tsx                  # Table (Desktop) / Card List (Mobile)
│   │   │   ├── new/page.tsx              # Form Upload Bukti (Camera/File Drag-and-Drop)
│   │   │   └── [id]/
│   │   │       ├── page.tsx              # Split Panel View (Desktop) / Tabbed View (Mobile)
│   │   │       └── investigation/
│   │   │           └── page.tsx          # Real-time Investigation Center (SSE & HITL)
│   └── page.tsx                          # Landing Page Publik dengan Branding pulih.png
├── components/
│   ├── brand/                            # Logo Components
│   │   ├── PulihLogo.tsx                 # Logo Vector / Image Client Component (pulih.png)
│   │   ├── ShieldIcon.tsx                # SVG Icon Perisai Biru + Centang Hijau
│   │   └── Favicon.tsx                   # App Favicon Generator (Shield Only)
│   ├── layout/
│   │   ├── DesktopSidebar.tsx            # Navigation Sidebar Kiri (Desktop)
│   │   ├── MobileBottomNav.tsx           # Fixed Bottom Nav dengan Icon Aksen (#37A1D9 / #30A479)
│   │   └── AppHeader.tsx                 # Top Header Bar (User Avatar, Notification, Ticket Badge)
│   ├── report/
│   │   ├── EvidenceUploader.tsx          # Dropzone dengan Border #37A1D9 & State #30A479
│   │   └── PiiWarningNotice.tsx          # Security Alert Box Data Privasi
│   ├── investigation/
│   │   ├── AgentTimelineTracker.tsx      # DAG Flow (Running: #37A1D9, Completed: #30A479)
│   │   ├── LiveTerminalLog.tsx           # Terminal Window (#0E152D Bg)
│   │   ├── RiskGaugeWidget.tsx           # Meter Semi-Circle Risiko
│   │   └── RiskIndicatorsList.tsx        # Daftar Temuan Indikator Ancaman
│   └── hitl/
│       ├── HumanApprovalCard.tsx         # High-Contrast HITL Approval Component
│       └── ModifyActionModal.tsx         # Modal Sunting Draf Aksi

3. SPESIFIKASI LAYOUT & IDENTITAS BRANDING: MOBILE VS DESKTOP

3.1 Integrasi Brand Logo (pulih.png) pada Navigasi Header & Sidebar

Desktop Sidebar Navigation (DesktopSidebar.tsx)

Background Sidebar: Slate Navy Surface (#16203B) dengan border kanan (#233154).

Brand Identity: Menampilkan gambar/vektor pulih.png secara utuh (Perisai Biru + Centang Hijau + Teks "PULIH" Emerald Green #30A479).

Tombol Aksi Utama: + Lapor Insiden Baru menggunakan warna gradasi Brand Blue (#37A1D9) ke Brand Green (#30A479) dengan efek shadow bercahaya.

import Link from 'next/link';
import Image from 'next/image';
import { LayoutDashboard, PlusCircle, History, FileBarChart, Settings } from 'lucide-react';

export function DesktopSidebar() {
  return (
    <aside className="hidden md:flex md:w-64 md:flex-col md:fixed md:inset-y-0 bg-pulih-surface border-r border-pulih-border">
      {/* Header Brand dengan Logo pulih.png */}
      <div className="flex items-center gap-3 px-6 h-20 border-b border-pulih-border">
        <Image src="/pulih.png" alt="PULIH Logo" width={38} height={38} className="object-contain" />
        <span className="font-bold text-xl text-pulih-green tracking-wider font-sans">PULIH</span>
      </div>

      <div className="flex-1 flex flex-col justify-between p-4">
        <nav className="space-y-2">
          <Link href="/dashboard" className="flex items-center gap-3 px-4 py-3 text-pulih-muted hover:text-pulih-text hover:bg-pulih-bg rounded-xl text-sm font-medium transition-colors">
            <LayoutDashboard className="w-5 h-5 text-pulih-blue" /> Dashboard
          </Link>
          <Link href="/reports/new" className="flex items-center gap-3 px-4 py-3 bg-gradient-to-r from-pulih-blue to-pulih-green hover:opacity-95 text-white rounded-xl text-sm font-semibold shadow-lg shadow-pulih-blue/20 transition-all">
            <PlusCircle className="w-5 h-5" /> Lapor Insiden Baru
          </Link>
          <Link href="/reports" className="flex items-center gap-3 px-4 py-3 text-pulih-muted hover:text-pulih-text hover:bg-pulih-bg rounded-xl text-sm font-medium transition-colors">
            <History className="w-5 h-5" /> Riwayat Laporan
          </Link>
          <Link href="/analytics" className="flex items-center gap-3 px-4 py-3 text-pulih-muted hover:text-pulih-text hover:bg-pulih-bg rounded-xl text-sm font-medium transition-colors">
            <FileBarChart className="w-5 h-5" /> Analitik Scam
          </Link>
        </nav>

        <div className="border-t border-pulih-border pt-4">
          <Link href="/settings" className="flex items-center gap-3 px-4 py-3 text-pulih-muted hover:text-pulih-text hover:bg-pulih-bg rounded-xl text-sm">
            <Settings className="w-5 h-5" /> Pengaturan
          </Link>
        </div>
      </div>
    </aside>
  );
}

Mobile Bottom Navigation Bar (MobileBottomNav.tsx)

Position: Fixed Bottom Bar di bagian bawah layar smartphone (md:hidden).

Warna Base: Deep Midnight Navy (#0E152D/95) dengan efek backdrop blur.

Highlight Center Button: Tombol pusat Lapor diapit oleh ikon Beranda, Riwayat, dan Profil dengan warna aksen Emerald Green (#30A479) dan Sky Blue (#37A1D9).

3.2 Component: AgentTimelineTracker.tsx (Visualisasi Agent State Machine)

Status Node Agen (Menyesuaikan Warna Brand):

Pending: Border dashed Slate (#64748B), Icon Clock.

Running / Active: Border solid Brand Sky Blue (#37A1D9) dengan efek glow pulse (animate-pulse) & Icon Spinner Blue.

Completed: Border solid Brand Emerald Green (#30A479) & Icon Check Circle Emerald Green (Mencerminkan centang hijau pada logo pulih.png).

Interrupted / Awaiting Approval: Border solid Amber Gold (#F59E0B) dengan banner peringatan HITL.

3.3 Component: HumanApprovalCard.tsx (Human-in-the-Loop Gate)

Desain UI: Card ber-latar #16203B dengan gradient border mencolok Amber-Rose.

Header Alert: "⚠️ DRAF TINDAKAN MEMERLUKAN PERSETUJUAN MANUSIA"

Tombol Otorisasi Utama:

[ SETUJUI & EKSEKUSI ]: Menggunakan warna Brand Emerald Green (#30A479) solid (bg-pulih-green hover:bg-pulih-greenHover text-white font-bold). Tombol ini secara eksplisit merepresentasikan tanda centang hijau pada logo pulih.png sebagai simbol persetujuan manusia.

[ TOLAK AKSI ]: Button Outline Rose Red (border-rose-500 text-rose-400 hover:bg-rose-500/10).

[ UBAH DRAF ]: Button Ghost Slate (text-pulih-muted hover:bg-pulih-border).

4. INTEGRASI CUSTOM HOOK (REAL-TIME SSE AGENT STREAM)

// Custom Hook integrasi Server-Sent Events (SSE) dengan status agen
import { useEffect, useState } from 'react';

export interface AgentEventData {
  node: string;
  status: 'running' | 'completed' | 'interrupted' | 'failed';
  message: string;
  timestamp: string;
}

export function useSseAgentStream(reportId: string) {
  const [events, setEvents] = useState<AgentEventData[]>([]);
  const [currentNode, setCurrentNode] = useState<string>('Orchestrator');
  const [isAwaitingApproval, setIsAwaitingApproval] = useState<boolean>(false);
  const [isCompleted, setIsCompleted] = useState<boolean>(false);

  useEffect(() => {
    if (!reportId) return;

    const eventSource = new EventSource(`/api/v1/investigations/${reportId}/stream`);

    eventSource.addEventListener('agent_status', (e) => {
      const data: AgentEventData = JSON.parse(e.data);
      setCurrentNode(data.node);
      setEvents((prev) => [...prev, data]);
    });

    eventSource.addEventListener('hitl_approval_required', () => {
      setIsAwaitingApproval(true);
    });

    eventSource.addEventListener('investigation_completed', () => {
      setIsCompleted(true);
      eventSource.close();
    });

    eventSource.onerror = (err) => {
      console.error("SSE Connection Error:", err);
      eventSource.close();
    };

    return () => {
      eventSource.close();
    };
  }, [reportId]);

  return { events, currentNode, isAwaitingApproval, isCompleted };
}

5. ACCESSIBILITY, RESPONSIVE & PWA SPECIFICATIONS

Brand Consistency: Seluruh halaman menggunakan paduan warna khas pulih.png (Midnight Navy #0E152D, Sky Blue #37A1D9, dan Emerald Mint #30A479).

PWA Manifest & Favicon:

Icon PWA menggunakan potongan perisai dan centang hijau dari pulih.png.

Theme color diatur ke #0E152D agar bar status browser seluler menyatu dengan tema aplikasi.

WCAG AA Compliance: Kontras rasio teks Slate 50 (#F8FAFC) di atas latar Deep Navy (#0E152D) mencapai 13.5:1 (jauh melampaui batas standar minimal 4.5:1).

Document end.