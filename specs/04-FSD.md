FUNCTIONAL SPECIFICATION DOCUMENT (FSD)

Nama Produk: PULIH (Agentic Digital Incident Response Platform)Versi: 1.0Tanggal: 13 Desember 2026Status: Approved for Engineering & UI/UX DevelopmentKonteks: Software Development Tech League Competition Project

1. PENDAHULUAN & GAMBARAN UMUM SISTEM

1.1 Tujuan Dokumen

Dokumen Spesifikasi Fungsional (Functional Specification Document / FSD) ini menjabarkan secara rinci perilakunya antarmuka pengguna (User Interface), alur fungsional pengguna dan sistem (User & System Flows), aturan bisnis (Business Rules), serta spesifikasi modul pada aplikasi PULIH. Dokumen ini menjadi acuan utama bagi tim Frontend, Backend, AI Engineer, dan UI/UX Designer dalam mengeksekusi pengembangan MVP Working Software.

1.2 Ringkasan Modul Fungsional

PULIH terdiri dari 7 modul fungsional utama:

MOD-01: Authentication & User Profile (Manajemen Pengguna & Akses Account)

MOD-02: Incident Reporting & Evidence Processing (Pelaporan & Pra-pemrosesan Bukti)

MOD-03: Multi-Agent AI Investigation Engine (Orchestration, Tool Calling, & SSE Streaming)

MOD-04: Transparent Risk Assessment (Skor Risiko, Indikator Ancaman, & Visualisasi)

MOD-05: Human-in-the-Loop (HITL) Action Approval (Pintu Persetujuan Tindakan Berisiko)

MOD-06: Incident Report Generation & Management (Generasi PDF & Dokumentasi Laporan)

MOD-07: Interactive Investigation Assistant (Tanya-Jawab & Re-investigasi Bertahap)

2. DOKUMEN SPESIFIKASI ALUR FUNGSIONAL (USER & SYSTEM FLOWS)

2.1 FSD-01: Modul Autentikasi & Registrasi (MOD-01)

Deskripsi: Memungkinkan pengguna mendaftar, masuk (login), dan mengelola profil akun secara aman.

Aktor: Pengguna Umum, Sistem Laravel Auth.

Alur Langkah (Flow Steps):

Pengguna membuka aplikasi PWA PULIH dan memilih menu "Masuk / Daftar".

Pengguna memasukkan Nama, Email, dan Kata Sandi.

Sistem memvalidasi format email dan kekuatan kata sandi.

Sistem menyimpan kata sandi terenkripsi (Bcrypt) di database PostgreSQL dan mengembalikan JWT Token / Session Cookie.

Pengguna diarahkan ke Dashboard Pengguna.

Aturan Bisnis (Business Rules):

Email harus unik di seluruh sistem.

Kata sandi minimal 8 karakter (kombinasi huruf dan angka).

Akses endpoint laporan dibatasi hanya untuk akun pemilik (RBAC).

2.2 FSD-02: Modul Pelaporan Insiden & Unggah Bukti Multimodal (MOD-02)

Deskripsi: Memungkinkan pengguna membuat laporan insiden penipuan digital baru dan mengunggah berkas bukti.

Aktor: Pengguna, Client PWA, Backend Laravel.

Alur Langkah (Flow Steps):

Pengguna menekan tombol "Buat Laporan Baru" di Dashboard.

Pengguna mengisi formulir: Judul Laporan, Kategori Insiden (Phishing, Transfer Palsu, APK Mencurigakan, dll.), Kronologi Kejadian, dan Waktu Kejadian.

Pengguna mengunggah berkas bukti (Screenshot Chat/Struk, Dokumen PDF/DOCX, atau memasukkan Tautan URL).

Client memvalidasi ukuran dan format berkas secara client-side.

Sistem backend Laravel menerima unggahan, menghitung Checksum SHA-256, menyimpan berkas di Storage Terisolasi, dan menerbitkan Nomor Tiket Unik (PLH-2026-XXXXX).

Sistem memicu modul PII Redaction Engine untuk menyensor data pribadi sensitif (NIK, CVV, OTP, Nomor Kartu) sebelum dikirim ke mesin AI.

Laporan berstatus Submitted dan didaftarkan ke antrean Redis Queue.

2.3 FSD-03: Modul Eksekusi Agentic AI & Tool Calling (MOD-03)

Deskripsi: Proses investigasi otomatis menggunakan Multi-Agent AI (LangGraph) dan eksekusi Tool Calling.

Aktor: Worker Python FastAPI, Orchestrator Agent, Tool Engine, LLM Gemini API.

Alur Langkah (Flow Steps):

Worker Python mengambil tugas investigasi dari Redis Queue dan menginisialisasi LangGraph Thread dengan report_id.

Orchestrator Agent menganalisis metadata dan menentukan rute agen (Conditional Routing):

Jika ada bukti gambar/screenshot -> Panggil Evidence & OCR Agent (ocr_vision_tool).

Jika terekstraksi Tautan URL -> Panggil Verification Agent (threat_lookup_tool / Safe Browsing API).

Jika terekstraksi Nomor Rekening/HP -> Panggil Verification Agent (Database Blacklist Lookup).

Setiap agen memperbarui Shared State (extracted_entities, verification_results).

Status eksekusi setiap node agen disiarkan secara real-time ke Frontend PWA via Server-Sent Events (SSE).

2.4 FSD-04: Modul Transparansi & Skor Risiko (MOD-04)

Deskripsi: Menyintesis hasil investigasi agen menjadi penilaian skor risiko dan penjelasan indikator ancaman.

Aktor: Risk Analysis Agent, Client PWA.

Alur Langkah (Flow Steps):

Risk Analysis Agent membaca Shared State lengkap (hasil OCR + verifikasi eksternal).

Agen menghitung Skor Risiko (0–100) dan mengklasifikasikan ke dalam 4 tingkatan:

0 - 25: LOW (Risiko Rendah / Indikasi Aman)

26 - 60: MEDIUM (Risiko Sedang / Perlu Waspada)

61 - 100: HIGH (Risiko Tinggi / Indikasi Strong Scam)

Tidakkurang bukti: UNDETERMINED (Belum Dapat Ditentukan)

Agen menyusun rincian Risk Indicators (contoh: "Domain URL baru dibuat 3 hari lalu", "Nomor rekening pernah dilaporkan 5 kali").

Sistem menyimpan hasil ke tabel risk_assessments dan menampilkan diagram gauge risiko di UI.

2.5 FSD-05: Modul Human-in-the-Loop (HITL) Action Approval (MOD-05)

Deskripsi: Pintu persetujuan manusia yang menahan tindakan berisiko tinggi hingga diotorisasi oleh pengguna.

Aktor: Response Agent, LangGraph Interrupt Gate, Pengguna, Frontend PWA.

Alur Langkah (Flow Steps):

Response Agent menyusun draf usulan tindakan (misal: Generasi Laporan PDF Resmi, Pendaftaran Rekening Penipu ke Blacklist Komunitas).

Orchestrator memicu fungsi interrupt_before pada LangGraph. Eksekusi agen berhenti sementara (paused).

Sistem mengubah status laporan menjadi Awaiting Approval dan mengirimkan event SSE ke PWA.

Frontend PWA menampilkan Human Approval UI Card yang berisi draf aksi dan opsi keputusan:

Approve (Setujui): Melanjutkan eksekusi agen ke pencetakan PDF dan pendaftaran blacklist.

Reject (Tolak): Membatalkan aksi eksternal dan menyimpan catatan penolakan.

Modify (Ubah): Pengguna menyunting parameter draf sebelum menyetujui.

Keputusan pengguna dikirim via POST /approve, dicatat di approvals audit log, dan eksekusi LangGraph dilanjutkan (resume).

2.6 FSD-06: Modul Generasi & Manajemen Laporan PDF (MOD-06)

Deskripsi: Mengkompilasi seluruh hasil investigasi dan log persetujuan menjadi dokumen PDF resmi.

Aktor: Report Generator Agent, PDF Report Tool, Backend Storage.

Alur Langkah (Flow Steps):

Setelah persetujuan diberikan (APPROVED), Report Generator Agent dipanggil.

Agen menyintesis Shared State (Nomor Tiket, Bukti, Temuan Agen, Skor Risiko, Log Persetujuan Manusia).

PDF Report Tool menyusun berkas PDF resmi terformat.

Berkas PDF disimpan di Private Object Storage dan URL unduhan aman dienkripsi.

Status laporan berubah menjadi Completed dan tombol "Unduh Laporan PDF" aktif di Dashboard PWA.

2.7 FSD-07: Modul Asisten Interaktif & Re-Investigasi (MOD-07)

Deskripsi: Percakapan lanjutan dengan AI mengenai temuan kasus dan penambahan bukti susulan.

Aktor: Pengguna, Investigation Assistant Agent.

Alur Langkah (Flow Steps):

Pengguna dapat mengajukan pertanyaan pada widget chat di halaman detail laporan (misal: "Mengapa laporan ini dinilai berisiko tinggi?").

Assistant Agent menjawab menggunakan konteks Shared State dan temuan investigasi yang tersimpan.

Jika pengguna mengunggah bukti tambahan pada laporan yang sudah selesai, sistem menaikkan versi laporan (v1.0 -> v1.1), mengeksekusi Incremental Re-Investigation (hanya memproses bukti baru), dan menggabungkan hasilnya ke skor risiko utama.

3. SPESIFIKASI RINCIAAN TAMPILAN PENGGUNA (UI/UX LAYOUT SPECIFICATIONS)

3.1 Tampilan Landing Page & Dashboard Pengguna

Landing Page:

Hero Section: Judul Visi PULIH, Penjelasan Singkat Agentic Incident Response, dan Tombol CTA "Mulai Pelaporan Insiden".

Section Transparansi: Penjelasan cara kerja Multi-Agent AI & Human-in-the-Loop Approval.

Dashboard Pengguna:

Stat Cards: Total Laporan, Laporan Diproses, Menunggu Persetujuan (Awaiting Approval), dan Laporan Selesai.

Tabel Daftar Laporan: Nomor Tiket (PLH-2026-XXXXX), Judul, Kategori, Tanggal, Status (Badge Berwarna), & Skor Risiko.

3.2 Tampilan Formulir Pelaporan & Evidence Upload UI

Form Inputs: Dropdown Kategori, Input Judul, Textarea Kronologi Kejadian, dan Datepicker Waktu Kejadian.

Drag-and-Drop Evidence Box:

Area unggah berkas yang mendukung multi-file upload (JPG, PNG, WEBP, PDF, DOCX, TXT).

Komponen PII Warning Notice: "Sistem secara otomatis menyensor data sensitif (NIK/Nomor Kartu). Jangan masukkan PIN/OTP pribadi."

Progress bar upload & indikator hash checksum SHA-256.

3.3 Tampilan Investigation Center (SSE Real-time Tracker)

Agent Execution Timeline:

Visualisasi alur node agen yang sedang bekerja secara real-time (Node Active: Animasi Pulse Spinner, Node Completed: Centang Hijau).

Log Aktivitas Agen:

[Evidence Agent]: "Mengekstrak teks dari screenshot struk transfer..."

[Verification Agent]: "Memeriksa reputasi nomor rekening 1234567890 ke basis data blacklist..."

[Risk Analysis Agent]: "Menghitung skor risiko berdasarkan 3 indikator ancaman..."

3.4 Tampilan Human Approval UI Card Component

Card Container: Panel khusus berwarna kontras yang muncul saat status Awaiting Approval.

Elemen UI:

Judul: "Draf Tindakan Diperlukan Persetujuan Manusia".

Ringkasan Usulan Aksi: "Terbitkan Laporan PDF Resmi dan Daftarkan Rekening [Bank X - 1234567890] ke Blacklist Komunitas".

Indikator Risiko: High Risk Score (85/100).

Action Buttons:

[ SETUJUI & EKSEKUSI ] (Tombol Utama Hijau/Biru).

[ TOLAK AKSI ] (Tombol Merah Outline).

[ UBAH DRAF ] (Tombol Sekunder dengan Modal Form).

4. ATURAN BISNIS & LOGIKA VALIDASI (BUSINESS RULES & VALIDATIONS)

ID Aturan

Modul

Aturan Bisnis & Logika Validasi

BR-01

Evidence Upload

Berkas gambar maks 10 MB, PDF maks 15 MB. Ekstensi di luar JPG, PNG, WEBP, PDF, DOCX, TXT akan ditolak otomatis oleh server.

BR-02

Security PII

Regex PII Redaction wajib memfilter format 16 digit NIK, 16 digit Nomor Kartu Kredit/Debit, dan 3 digit CVV sebelum dikirim ke LLM.

BR-03

Evidence Hierarchy

Temuan faktual dari Threat Lookup Tool (seperti domain terdaftar phishing atau rekening terdaftar di blacklist) berbobot 70% dalam penentuan Risk Score dibanding inferensi teks LLM.

BR-04

HITL Otorisasi

Tidak ada laporan PDF resmi atau registrasi blacklist yang dapat diterbitkan tanpa record status APPROVED pada tabel approvals.

BR-05

API Fallback

Panggilan API Gemini jika mengalami timeout > 10 detik akan dicoba ulang (retry) maks 3x dengan exponential backoff. Jika gagal, beralih ke LLM Fallback Service.

BR-06

Rate Limiting

Pengguna dibatasi maksimal membuat 5 laporan per jam dan 20 laporan per hari untuk mencegah penyalahgunaan API token.

5. SKEMA TRANSISI STATUS LAPORAN (STATE TRANSITION MATRIX)

  [Draft]
     │
     ▼ (User Click Submit)
[Submitted] ──► (Job Enqueued to Redis)
     │
     ▼
[Processing] ──► (Evidence Extraction & PII Redaction)
     │
     ▼
[Investigating] ──► (Multi-Agent Tool Calling & Reasoning)
     │
     ├── (Risk Analysis Complete & Critical Action Proposed)
     │        │
     │        ▼ (LangGraph Interrupt Triggered)
     │   [Awaiting Approval]
     │        │
     │        ├── (User Clicks Approve) ──► [Completed] (PDF Generated)
     │        └── (User Clicks Reject)  ──► [Completed] (Action Cancelled & Logged)
     │
     └── (System / Unrecoverable Error)
              │
              ▼
           [Failed] ──► (Allow User to Retry)

Document end.