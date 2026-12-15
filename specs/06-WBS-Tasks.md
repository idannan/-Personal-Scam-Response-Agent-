TASK BREAKDOWN & WORK BREAKDOWN STRUCTURE (WBS)

Nama Produk: PULIH (Agentic Digital Incident Response Platform)Timeline Development: 30 Hari (4 Minggu / 5 Fase Sprint)Tujuan: Persiapan Produk Utuh (Working Software) & Dokumen Proposal Teknis Kompetisi Tech League

FASE 1: PERENCANAAN, ENVIRONMENT SETUP & ARSITEKTUR (HARI 1 - 5)

1.1 Inisialisasi Repository & Environment

[x] TASK-101: Setup Monorepo / Multi-repository (Frontend Next.js 14, Backend Laravel 11, Agent Service FastAPI).

[x] TASK-102: Konfigurasi Docker Environment untuk local development (PostgreSQL, Redis, Adminer).

[x] TASK-103: Setup Environment Variables & API Key Management (Google Gemini API, Supabase, Redis).

1.2 Basis Data & Kontrak API

[x] TASK-104: Eksekusi Skema Migrasi Database PostgreSQL (users, reports, evidences, investigations, risk_assessments, approvals, audit_logs).

[x] TASK-105: Penyusunan API Specs / OpenAPI Documentation (Endpoints Pelaporan, Upload Bukti, SSE Stream, & Approval).

[x] TASK-106: Definisi Pydantic Shared State Model (AgentSharedState) untuk pertukaran data antaragen.

FASE 2: PENGEMBANGAN AGENT CORE & TOOL CALLING ENGINE (HARI 6 - 12)

2.1 LangGraph State Machine & Orchestrator

[x] TASK-201: Implementasi LangGraph Directed Acyclic Graph (DAG) Engine pada FastAPI.

[x] TASK-202: Pembangunan Orchestrator Agent (Logic Conditional Routing berbasis metadata bukti).

[x] TASK-203: Setup PostgreSQL Checkpointer pada LangGraph untuk persistensi status investigasi.

2.2 Integrasi Tool Calling Eksternal

[x] TASK-204: Pengembangan ocr_vision_tool menggunakan Gemini 1.5 Flash Vision untuk ekstraksi teks & entitas (rekening, nama, HP, URL).

[x] TASK-205: Pengembangan document_parser_tool untuk ekstraksi file PDF & DOCX.

[x] TASK-206: Pengembangan threat_lookup_tool untuk query reputasi URL (Google Safe Browsing API) & basis data blacklist rekening.

2.3 Reasoning Risk Analysis & HITL Interrupt Gate

[x] TASK-207: Pembangunan Classification & Risk Analysis Agent (Penghitungan Skor Risiko 0–100 & Penyusunan Indikator Ancaman).

[x] TASK-208: Implementasi Human-in-the-Loop (HITL) Interrupt Gate (interrupt_before) pada LangGraph untuk menahan eksekusi aksi berisiko tinggi.

[x] TASK-209: Pembangunan Report Generator Agent & integrasi library pembuat PDF laporan resmi insiden.

FASE 3: INTEGRASI BACKEND & FRONTEND PWA (HARI 13 - 19)

3.1 Backend Laravel Core & Antrean Redis

[x] TASK-301: Implementasi Autentikasi JWT & Role-Based Access Control (RBAC) pada Laravel.

[x] TASK-302: Integrasi Redis Queue Producer (Laravel) & Worker Consumer (Python FastAPI).

[x] TASK-303: Pembuatan Endpoint Server-Sent Events (SSE) untuk streaming status progres agen secara real-time.

3.2 Frontend PWA & Interaksi Pengguna (Next.js 14)

[x] TASK-304: Slicing UI Landing Page & Dashboard Pengguna (Next.js + Tailwind CSS + Shadcn UI).

[x] TASK-305: Pengembangan Formulir Pelaporan & Drag-and-Drop Evidence Upload Component.

[x] TASK-306: Pengembangan UI Investigation Center dengan tracker progres agen real-time.

[x] TASK-307: Pembangunan Human Approval UI Card Component (Tombol Approve, Reject, & Form Feedback).

[x] TASK-308: Integrasi PDF Viewer Component untuk pratinjau dan unduh Laporan Insiden.

FASE 4: KEAMANAN, GUARDRAILS & EVALUASI BENCHMARK (HARI 20 - 25)

4.1 Keamanan Data & Prompt Injection Guardrails

[x] TASK-401: Implementasi Modul PII Redaction (Sensor otomatis NIK, CVV, OTP pada teks sebelum dikirim ke LLM).

[x] TASK-402: Penerapan Pembatas String <user_evidence> & System Prompt Isolation untuk mencegah Prompt Injection.

[x] TASK-403: Validasi Output LLM menggunakan Pydantic Output Parser terstruktur.

4.2 Pengujian & Evaluasi Ketepatan Hasil AI

[x] TASK-404: Penyusunan Golden Evaluation Dataset (50+ sampel nyata transfer palsu, surat phishing, link APK bodong, & pesan aman).

[x] TASK-405: Pengujian Benchmark Precision & Recall Risk Scoring (Target F1-Score >= 0.90 & Zero False-Safe Rate).

[x] TASK-406: Pengujian Fault Tolerance (Graceful Degradation saat API eksternal offline & Resume State Test).

FASE 5: DEPLOYMENT LIVE & DOKUMEN PROPOSAL TEKNIS (HARI 26 - 30)

5.1 Cloud Deployment & Production Readiness

[x] TASK-501: Deployment Frontend PWA ke Vercel Serverless Network.

[x] TASK-502: Deployment Backend Laravel & Python Agent Engine Container ke Railway / Render.

[x] TASK-503: Setup Production Managed Database (Supabase PostgreSQL) & Storage S3 Bucket.

[x] TASK-504: Final End-to-End User Acceptance Testing (UAT).

5.2 Penyusunan Berkas Lomba & Pitch Deck

[x] TASK-505: Penyusunan Proposal Teknis 10 Halaman sesuai format resmi guidebook Tech League.

[x] TASK-506: Pembuatan Screenshot Aplikasi Utuh (3–6 Tangkapan Layar Utama) untuk Lampiran Proposal.

[x] TASK-507: Pembuatan Video Walkthrough / Live Demo Simulasi Kasus Insiden.

Document end.