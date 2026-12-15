PRODUCT REQUIREMENT DOCUMENT (PRD)

Nama Produk: PULIH (Agentic Digital Incident Response Platform)Versi: 1.0Tanggal: 13 Desember 2026Status: Approved for MVP DevelopmentKonteks: Kompetisi Software Development Tech League (Tema: Agentic Era: Human-AI Collaboration in the Digital Economy)

1. RINGKASAN EKSEKUTIF (EXECUTIVE SUMMARY)

1.1 Visi Produk

PULIH adalah platform respons insiden penipuan digital berbasis Progressive Web Application (PWA) yang menggabungkan keandalan Multi-Agent AI dengan kendali penuh di tangan manusia (Human-in-the-Loop). PULIH mentransformasi pelaporan penipuan digital yang mulanya ambigu menjadi proses investigasi terstruktur, terbukti, dan menghasilkan draf penanganan konkret.

1.2 Masalah Utama (Problem Statement)

Maraknya Penipuan Digital: Meningkatnya kasus phishing, bukti transfer palsu, undangan APK mencurigakan, dan rekayasa sosial di sektor ekonomi digital Indonesia.

Kelumpuhan Keputusan Korban: Korban sering tidak tahu indikator teknis mana yang berbahaya dan ke mana harus melapor atau bertindak setelah menemukan indikasi penipuan.

Analisis Manual Lambat & Tidak Terstruktur: Penanganan laporan oleh otoritas/institusi memakan waktu lama, sedangkan masyarakat membutuhkan konfirmasi dan mitigasi instan.

1.3 Solusi Produk

PULIH menghadirkan sistem agen AI otonom yang bekerja secara transparan: memproses bukti multimodal (gambar/dokumen/URL), memanggil tools teknis eksternal (Tool Calling), menghitung skor risiko transparan, serta menyusun draf mitigasi yang wajib diotorisasi manusia (Approval Gate) sebelum dieksekusi.

2. TARGET PENGGUNA & PERSONA

2.1 Target Pengguna

Masyarakat Umum & Gen Z: Pengguna aktif transaksi digital, e-commerce, dan dompet digital yang menerima pesan/transaksi mencurigakan.

Keluarga / Lansia (Pendamping Digital): Pengguna awam yang membutuhkan bantuan validasi dari anggota keluarga atau pendamping teknis.

Administrator Platform: Tim pengelola operasional yang memantau tren penipuan dan mengelola basis data reputasi/blacklist.

2.2 User Personas

Persona A: Farhan (21 tahun, Mahasiswa Gen Z)

Kebutuhan: Memeriksa dengan cepat apakah tawaran kerja freelance atau tautan promo yang diterimanya aman.

Pain Point: Ragu-ragu membedakan tautan resmi vs tautan phishing.

Persona B: Ibu Rina (48 tahun, Ibu Rumah Tangga / Pelaku UMKM)

Kebutuhan: Memastikan apakah bukti transfer yang dikirim pembeli asli atau palsu.

Pain Point: Tidak paham istilah teknis cybersecurity, butuh saran Bahasa Indonesia yang jelas.

3. RUANG LINGKUP & PRIORITAS FITUR (PRD SCOPE)

3.1 Prioritas Fitur (MoSCoW Matrix)

Must-Have (MVP 30 Hari):

PWA Responsive UI (Next.js + Tailwind).

Auth System & Private Dashboard.

Multi-Agent AI Investigation Engine (LangGraph + Gemini 1.5).

Multimodal Evidence Processing (Screenshot OCR, PDF Parser, URL Lookup).

Transparent Risk Scoring & Indicator Explanation.

Human-in-the-Loop Approval Gate (Approve/Reject/Modify).

Automated PDF Incident Report Generation.

Audit Trail & Execution Logs.

Should-Have:

Incremental Evidence Re-Investigation (Tambah bukti susulan v1.0 -> v1.1).

Interactive AI Assistant (Q&A seputar temuan investigasi).

Could-Have (Post-MVP):

Multi-language support (English/Indonesian regional accents).

Direct integration to Bank/Police complaint APIs via authorized webhooks.

Won't-Have (MVP):

Native iOS/Android apps, Forensic malware sandbox execution (.EXE/.APK full execution).

4. USER STORIES & ACCEPTANCE CRITERIA

EPISODE 1: Incident Reporting & Evidence Upload

US-01: Sebagai pengguna, saya ingin mengunggah tangkapan layar chat/bukti transfer atau dokumen PDF agar sistem dapat memprosesnya.

Acceptance Criteria:

Mendukung format JPG, PNG, WEBP (Max 10MB) dan PDF (Max 15MB).

Memverifikasi MIME type dan menghitung hash SHA-256 berkas.

Menampilkan sensor otomatis (PII Redaction) pada draf sebelum diproses LLM.

EPISODE 2: Multi-Agent AI Investigation & Tool Calling

US-02: Sebagai pengguna, saya ingin agen AI memeriksa reputasi tautan atau nomor rekening secara otomatis tanpa saya harus mengecek manual.

Acceptance Criteria:

Orchestrator melakukan Task Decomposition dan Conditional Routing sesuai jenis bukti.

Agen memanggil OCR Tool, Document Parser, dan Threat Lookup API.

Progres investigasi agen ditampilkan secara real-time di UI (non-blocking).

EPISODE 3: Risk Assessment & Transparency

US-03: Sebagai pengguna, saya ingin melihat skor risiko beserta alasan indikatornya agar saya paham tingkat bahayanya.

Acceptance Criteria:

Menyajikan Skor Risiko (0–100) & Kategori (Rendah/Sedang/Tinggi/Belum Ditentukan).

Memisahkan secara eksplisit antara Confidence Score AI dan Tingkat Risiko.

Menampilkan daftar Risk Indicators berbasis bukti teknis.

EPISODE 4: Human-in-the-Loop (HITL) Action Approval

US-04: Sebagai pengguna, saya ingin meninjau dan menyetujui draf aksi mitigasi sebelum tindakan eksternal dikirim.

Acceptance Criteria:

Sistem menahan (interrupt) eksekusi tindakan berisiko tinggi.

UI menyediakan tombol Approve, Reject, dan Modify.

Semua interaksi HITL dicatat secara immutable di database approvals.

EPISODE 5: Incident Report Generation

US-05: Sebagai pengguna, saya ingin mengunduh laporan PDF resmi dari insiden yang telah diinvestigasi.

Acceptance Criteria:

Dokumen PDF berisi ID Laporan, Ringkasan, Temuan Bukti, Penilaian Risiko, & Log Persetujuan.

Berkas PDF terlindungi dan dapat diunduh langsung dari Dashboard.

5. SPESIFIKASI ARSITEKTUR & ALUR KERJA SISTEM

5.1 System Architecture Overview

+-----------------------------------------------------------------------+
|                            FRONTEND (PWA)                             |
|                Next.js 14 + Tailwind CSS + Shadcn UI                  |
+-----------------------------------+-----------------------------------+
                                    | (REST API / SSE)
+-----------------------------------v-----------------------------------+
|                            BACKEND SERVICES                           |
|             Laravel (Auth & Core DB) + FastAPI (Agent API)            |
+-----------------------------------+-----------------------------------+
                                    | (Redis Queue)
+-----------------------------------v-----------------------------------+
|                        AGENT CORE & ORCHESTRATION                     |
|           LangGraph + Google Gemini 1.5 Flash/Pro + Python           |
|                                                                       |
|  [Orchestrator] -> [Evidence/OCR] -> [Verification] -> [Risk Analysis]|
|        |                                                    |         |
|        +-----> [HITL APPROVAL GATE] <-----------------------+         |
|                       |                                               |
|                  (Approve) -> [Response Agent] -> [PDF Report]        |
+-----------------------------------+-----------------------------------+
                                    |
+-----------------------------------v-----------------------------------+
|                          DATABASE & STORAGE                           |
|             PostgreSQL (Supabase) + Private Object Storage            |
+-----------------------------------------------------------------------+

5.2 Multi-Agent Shared State Schema

interface SharedState {
  report_id: string;
  user_id: string;
  evidence_list: Array<{
    file_path: string;
    sha256: string;
    mime_type: string;
  }>;
  extracted_entities: {
    bank_accounts: string[];
    phone_numbers: string[];
    urls: string[];
    raw_text: string;
  };
  verification_results: Array<{
    source: string;
    entity: string;
    is_blacklisted: boolean;
    threat_score: number;
  }>;
  classification: {
    category: string;
    confidence: number;
  };
  risk_assessment: {
    score: number; // 0 - 100
    level: 'LOW' | 'MEDIUM' | 'HIGH' | 'UNDETERMINED';
    indicators: string[];
  };
  proposed_actions: Array<{
    action_id: string;
    type: 'GENERATE_REPORT' | 'SEND_NOTIF' | 'COMMUNITY_BLACKLIST';
    payload: object;
  }>;
  approval_status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'MODIFIED';
}

6. KEBUTUHAN NON-FUNGSIONAL (NFR)

Security & Privacy:

PII Redaction otomatis untuk data sensitif pada screenshot/dokumen.

Enkripsi TLS 1.3 in-transit, AES-256 at-rest.

Isolasi berkas bukti pada private storage.

Performance & Latency:

OCR & Extraksi Bukti: Maximum 10 detik.

End-to-End Multi-Agent Reasoning: Maximum 30 detik.

Server-Sent Events (SSE) untuk update status real-time tanpa UI blocking.

Reliability & Fallback:

Persistensi State via LangGraph PostgreSQL Checkpointer.

Graceful degradation saat API reputasi eksternal offline.

Automatic Retry (3x exponential backoff) untuk panggilan API AI.

Safety & Guardrails:

Input Sanitization untuk mencegah Prompt Injection.

System Instruction Isolation & Structured Pydantic Output Validation.

7. METRIK KEBERHASILAN (KPIs & COMPETITION METRICS)

Metrik

Target MVP

Relevansi Kriteria Penilaian

Agentic AI & HITL Compliance

100% alur kerja otonom dengan Approval Gate

25% - 30% Bobot Penilaian Utama

Precision & Recall Risk Scoring

F1-Score >= 0.90

Kualitas Reasoning & Keakuratan AI

Zero False-Safe Rate

0% Toleransi penipuan lolos sebagai "Aman"

Keandalan Keamanan Sistem

Tool Calling Accuracy

>= 95% eksekusi tool tepat sasaran

Implementasi Teknis Tool Calling

User Task Completion Time

< 2 menit dari upload hingga PDF laporan

Usability & Product Experience

8. ROADMAP DEVELOPMENT (30-DAY SPRINT PLAN)

Week 1: Foundations & Agent Core

Setup Repository (Next.js, FastAPI, PostgreSQL).

Implementasi LangGraph State Machine, Gemini API Integration, & Basic OCR Tool.

Week 2: Backend Integration & Tool Calling

Integrasi Laravel API + Redis Queue + FastAPI Agent Service.

Pengecekan reputasi Threat Lookup Tool & Human-in-the-Loop Interrupt Logic.

Week 3: Frontend PWA & UI Polish

Slicing UI Dashboard, Form Pelaporan, Investigation Center, & HITL Approval UI.

Implementasi PDF Report Generation.

Week 4: Testing, Benchmark & Final Pitch Prep

Pengujian Golden Evaluation Dataset (50+ sampel penipuan).

Deployment Live di Vercel & Railway.

Penyusunan Proposal Teknis 10 Halaman & Video Pitch Deck.

Document end.