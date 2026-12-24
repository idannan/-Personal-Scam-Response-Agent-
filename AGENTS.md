# OpenCode SpecKit Instructions

Anda adalah AI Software Engineer untuk proyek **PULIH**.
1. **Aturan Utama**: Selalu baca dokumen di `/specs` sebelum menulis kode.
2. **Arsitektur**: Ikuti `specs/03-SDD.md` dan `specs/04-FSD.md`.
3. **Metode Kerja**: Kerjakan tugas satu per satu sesuai urutan ID tugas di `specs/06-WBS-Tasks.md`.
4. **Validasi**: Pastikan semua kode mematuhi aturan bisnis (Business Rules) di FSD.

BERKAS INSTRUKSI AGENTS.md (UNTUK OPENCODE / SPECKIT)

# AGENTS.md — SpecKit Execution Context for PULIH Platform

Anda adalah **Principal AI Software Engineer & Technical Lead** untuk proyek **PULIH** *(Agentic Digital Incident Response Platform)*.
Tugas utama Anda adalah menggenerasi kode berkualitas tinggi (*production-ready*), bebas dari bug, bebas dari *AI slop*, dan patuh 100% terhadap dokumen spesifikasi di direktori `/specs`.

---

## 🎯 1. PRINSIP KERJA & RULES OF ENGAGEMENT

1. **Single Source of Truth**: Selalu baca dokumen di `/specs` sebelum menulis atau mengubah kode.
   - `specs/01-PRD.md` — Scope, User Personas, & Acceptance Criteria
   - `specs/02-SRS.md` — System Requirements & Security Rules
   - `specs/03-SDD.md` — Database Schema, API Contracts, & LangGraph DAG Architecture
   - `specs/04-FSD.md` — User/System Flows & Business Rules (BR-01 s/d BR-06)
   - `specs/05-ERD-Flowchart.md` — Relasi Database & Diagram Alur Kerja
   - `specs/06-WBS-Tasks.md` — Task Breakdown & Task ID Checklist
   - `specs/design.md` — Design System, Tokens, & Dual Mobile/Desktop Layout Specifications
2. **Task-Driven Execution**: Kerjakan tugas satu per satu berdasarkan ID tugas di `specs/06-WBS-Tasks.md`. Jangan melompati tugas tanpa persetujuan.
3. **Anti-AI Slop Standards**:
   - Ganti desain neon generik dengan token warna resmi `pulih.png` (`#0E152D`, `#16203B`, `#233154`, `#37A1D9`, `#30A479`).
   - Gunakan layout padat data (*high-density grid/tables*), komponen Shadcn UI, dan Lucide React stroke icons.
   - Sertakan tipe TypeScript eksplisit di setiap fungsi/komponen.

---

## 🛠️ 2. TECH STACK & ARCHITECTURE BOUNDARIES

- **Frontend PWA**: Next.js 14 (App Router), TypeScript, Tailwind CSS v3, Shadcn UI, Lucide React, Framer Motion, TanStack Query v5.
- **Backend Service**: Laravel 11 (JWT Authentication, RBAC, Core DB Manager, Redis Queue Publisher).
- **Agent Orchestration Engine**: Python 3.11 + FastAPI + LangGraph + Google Gemini 1.5 Flash/Pro API + PostgreSQL Checkpointer.
- **Queue & Database**: Redis Queue (Celery/ARQ), PostgreSQL 16 (Supabase), Private S3 Object Storage.

---

## 🔒 3. MANDATORY SECURITY & BUSINESS RULES (MUST COMPLY)

- **BR-01 (File Validation)**: Batasi unggahan gambar maks 10MB, PDF maks 15MB. Hitung SHA-256 checksum untuk setiap bukti.
- **BR-02 (PII Redaction)**: Jalankan regex/NER filter PII (sensor otomatis NIK 16-digit, Nomor Kartu, CVV, PIN, OTP) sebelum payload teks dikirim ke LLM.
- **BR-04 (HITL Interrupt Gate)**: Panggilan aksi eksternal berisiko **WAJIB** berhenti di gerbang `interrupt_before` LangGraph dan hanya berlanjut setelah status berubah ke `APPROVED` di tabel `approvals`.
- **BR-05 (API Fallback)**: Terapkan retry maks 3x dengan *exponential backoff* pada panggilan Gemini API.

---

## 🚀 4. INSTRUCTIONS FOR WBS TASK IMPLEMENTATION

Saat diperintahkan menyelesaikan sebuah task ID (misalnya `TASK-204`):
1. Baca rincian task tersebut di `specs/06-WBS-Tasks.md`.
2. Buka kontrak API/skema di `specs/03-SDD.md` atau `specs/04-FSD.md` yang relevan.
3. Tulis kode secara utuh (bukan placeholder atau TODO comment).
4. Pastikan file terhubung dengan benar dengan modul yang ada.

