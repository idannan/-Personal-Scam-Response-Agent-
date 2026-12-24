# MyPulih

Aplikasi pendamping respons korban penipuan online — membantu mencatat
kejadian, menyimpan bukti, dan menelusuri langkah tindak lanjut secara
terstruktur.

> Status: monorepo terinisialisasi (TASK-101), infrastruktur lokal native (TASK-102),
> manajemen environment variable / API key (TASK-103), skema database
> PostgreSQL (TASK-104), kontrak API OpenAPI (TASK-105), shared state
> Pydantic antaragen (TASK-106), DAG engine LangGraph di FastAPI
> (TASK-201), orchestrator routing + conflict resolver (TASK-202),
> PostgreSQL checkpointer (TASK-203), OCR/Vision tool Gemini (TASK-204),
> document parser PDF/DOCX (TASK-205), threat lookup (TASK-206),
> classification/risk analysis deterministik (TASK-207), dan HITL approval
> gate + endpoint keputusan (TASK-208).
> Rincian produk dan desain berada di folder [`specs/`](specs/).

## Spesifikasi

| Dokumen | Isi |
|---|---|
| [01-PRD.md](specs/01-PRD.md) | Product Requirement Document |
| [02-SRS.md](specs/02-SRS.md) | Software Requirements Specification |
| [03-SDD.md](specs/03-SDD.md) | Software Design Document |
| [04-FSD.md](specs/04-FSD.md) | Functional Specification Document |
| [05-ERD-Flowchart.md](specs/05-ERD-Flowchart.md) | Database ERD & system flowchart |
| [06-WBS-Tasks.md](specs/06-WBS-Tasks.md) | Task breakdown & checklist |

Urutan pengerjaan yang disarankan: PRD → SRS → SDD/FSD/ERD → WBS.

## Struktur folder

```
my-pulih-app/
├── apps/
│   ├── frontend/       # Next.js 14 PWA (TypeScript, Tailwind)
│   ├── backend/        # Laravel 11 REST API (PHP >= 8.2)
│   └── agent-service/  # FastAPI agent engine (Python 3.12)
├── docker-compose.yml # PostgreSQL, Redis, Adminer (mesin ber-Docker)
├── specs/     # dokumen spesifikasi 01–06
├── AGENTS.md  # instruksi konteks untuk AI engineer
└── README.md
```

## Menjalankan aplikasi (scaffold TASK-101)

```bash
# Frontend — http://localhost:3000
cd apps/frontend && npm install && npm run dev

# Backend — http://localhost:8000 (PHP 8.3 via MAMP, belum di PATH)
cd apps/backend && composer install && php artisan serve

# Agent service — http://127.0.0.1:8000/health
cd apps/agent-service && python3 -m venv .venv && source .venv/bin/activate \
  && pip install -r requirements.txt && uvicorn main:app --reload --port 8000
```

> Catatan backend: `composer install` memerlukan `--no-blocking` pada
> Composer 2.10+ karena semua rilis Laravel 11 terblokir security
> advisory. Flag ini hanya untuk instalasi lokal proyek ini.

## Infrastruktur lokal (TASK-102)

Di MacBook Air Monterey ini service dijalankan **native tanpa VM** —
Docker Desktop/OrbStack versi sekarang mensyaratkan macOS 14+, jadi
jalur Docker tidak bisa dipakai di sini:

| Service | Cara jalan | Alamat lokal | Kredensial dev |
|---|---|---|---|
| PostgreSQL 18 | native (EDB, sudah terinstall) | `127.0.0.1:5432`, db `pulih` | user `pulih` / `pulih_dev` |
| Redis 7.2.7 | native (build tarball resmi, `~/.pulih-dev/redis-bin`) | `127.0.0.1:6379` | tanpa password |
| Adminer 6.3.2 | file PHP tunggal via MAMP PHP 8.3 | http://127.0.0.1:8081 (server `127.0.0.1:5432`) | sama dengan PostgreSQL |

```bash
# PostgreSQL (start/stop)
sudo -u postgres /Library/PostgreSQL/18/bin/pg_ctl -D /Library/PostgreSQL/18/data -l /tmp/pg.log start
sudo -u postgres /Library/PostgreSQL/18/bin/pg_ctl -D /Library/PostgreSQL/18/data stop

# Redis (binary di ~/.pulih-dev/redis-bin, data di ~/.pulih-dev/redis)
~/.pulih-dev/redis-bin/bin/redis-server --bind 127.0.0.1 -::1 --protected-mode yes --port 6379 --appendonly yes --daemonize yes --dir ~/.pulih-dev/redis
~/.pulih-dev/redis-bin/bin/redis-cli shutdown   # stop

# Adminer — jalankan hanya saat diperlukan (stop: Ctrl+C)
/Applications/MAMP/bin/php/php8.3.36/bin/php -S 127.0.0.1:8081 -t ~/.pulih-dev/adminer
```

Di mesin dengan Docker yang didukung (macOS 14+), service yang sama
bisa dijalankan lewat [`docker-compose.yml`](docker-compose.yml):
PostgreSQL 16 di host `5433`, Redis 7 di `6379`, Adminer 4 di `8081`
(`docker compose up -d`). Kredensial compose sama-sama dev-only;
manajemen env yang sesungguhnya adalah TASK-103.

## Environment variables & API key (TASK-103)

Tiap aplikasi punya **template ter-commit** (tanpa nilai rahasia) dan
**file lokal yang di-gitignore**. Salin template lalu isi nilai lokal Anda:

| App | Template (commit) | File lokal (gitignore) | Isi utama |
|---|---|---|---|
| Backend Laravel | `apps/backend/.env.example` | `apps/backend/.env` | `DB_*` PostgreSQL, `SESSION_DRIVER`/`QUEUE_CONNECTION`/`CACHE_STORE=redis`, `REDIS_*`, `GEMINI_*`, `SUPABASE_*` |
| Agent FastAPI | `apps/agent-service/.env.example` | `apps/agent-service/.env` | `GEMINI_*`, `REDIS_*`, `DATABASE_URL` checkpointer, `SUPABASE_*` |
| Frontend Next.js | `apps/frontend/.env.example` | `apps/frontend/.env.local` | hanya `NEXT_PUBLIC_*` (non-rahasia) |

Koneksi lokal sudah diarahkan ke infra TASK-102: PostgreSQL
`127.0.0.1:5432` (db/user `pulih`, password dev `pulih_dev`) dan Redis
`127.0.0.1:6379` tanpa password. Laravel memakai driver `phpredis` —
di MAMP PHP 8.3, `igbinary.so` harus di-load sebelum `redis.so`
(keduanya sudah diaktifkan di `php.ini`).

**API key tidak disimpan di repo.** Nilai `GEMINI_API_KEY`,
`SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, dan `SUPABASE_DB_URL`
sengaja dikosongkan. Ambil Gemini API key dari Google AI Studio dan
kredensial Supabase dari *Project Settings → API*, lalu isi **hanya** di
file `.env` lokal masing-masing aplikasi. Endpoint `/health` tetap jalan
tanpa key; fitur LLM (TASK-204) baru aktif setelah `GEMINI_API_KEY` diisi.

Aturan yang berlaku:

- File `.env`, `.env.local`, dan `.venv/` sudah ter-cover `.gitignore`.
- Prefix `NEXT_PUBLIC_` **hanya** untuk nilai yang boleh dikirim ke browser.
- `SUPABASE_SERVICE_ROLE_KEY` hanya untuk backend/agent, jangan pernah
  dipakai di frontend atau dilewatkan melalui SSE/UI.
- Jangan reuse password dev `pulih_dev` di environment bersama; rotasi
  API key secara berkala dan cabut key yang pernah terekspos.

## Skema database PostgreSQL (TASK-104)

Tujuh tabel domain dibuat lewat migrasi Laravel di
`apps/backend/database/migrations/`, mengikuti DDL di `specs/03-SDD.md`:

| Tabel | Peran |
|---|---|
| `users` | akun; UUID, `password_hash`, `role` (`user`/`admin`) |
| `reports` | laporan insiden; `ticket_number` unik, status & versi |
| `evidences` | berkas bukti + checksum SHA-256 & teks ekstraksi |
| `investigations` | sesi LangGraph; `thread_id` unik, status eksekusi |
| `risk_assessments` | skor 0–100, level, confidence, indikator `jsonb` (1:1 per investigasi) |
| `approvals` | keputusan HITL; `PENDING`/`APPROVED`/`REJECTED`/`MODIFIED` |
| `audit_logs` | jejak aktivitas append-only |

Semua primary key ber-UUID v4 dan timestamp memakai `timestamptz`.
CHECK constraint mengunci enum status/role serta rentang skor; FK memakai
`CASCADE`, kecuali `audit_logs.report_id` yang `SET NULL`. Index kinerja:
`idx_reports_user_id`, `idx_evidences_report_id`,
`idx_investigations_thread_id` (unique), dan `idx_approvals_report_id`.
Tabel infra Laravel (`cache`, `cache_locks`, `jobs`, `job_batches`,
`failed_jobs`) sengaja dipertahankan sebagai fallback meski runtime
memakai Redis.

`audit_logs` bersifat **append-only**: trigger PostgreSQL menolak
`UPDATE`, `DELETE`, dan `TRUNCATE` (ERD:113, SDD:65).

```bash
cd apps/backend
/Applications/MAMP/bin/php/php8.3.36/bin/php artisan migrate:fresh --force
/Applications/MAMP/bin/php/php8.3.36/bin/php artisan migrate:status
```

`migrate:fresh` menghapus seluruh tabel — jangan dijalankan setelah ada
data yang ingin dipertahankan.

## Kontrak API OpenAPI (TASK-105)

Spesifikasi API ada di [`docs/openapi.yaml`](docs/openapi.yaml) (OpenAPI
3.0.3): 9 operasi atas 8 path, lengkap dengan skema request/response,
skema `bearerAuth` JWT, dan contoh SSE. Endpoint berlabel
`x-status: planned` (register/login serta unduh PDF) adalah kontrak awal
untuk TASK-301/209/303 dan belum diimplementasikan.

Aturan bisnis yang tertanam di spec: BR-01 (format & batas ukuran berkas),
BR-02 (PII redaction sebelum LLM), BR-04 (PDF/blacklist hanya setelah
status `APPROVED`), dan BR-06 (batas 5/jam serta 20/hari, respons 429).
Detail event SSE (`agent_status`, `hitl_approval_required`) berada di
extension `x-sse-events` pada operasi stream.

Spec dibuat lebih dulu dari implementasi sesuai urutan WBS. Setiap
perubahan route/controller di task berikutnya wajib meng-update file ini
agar kontrak tidak melenceng. Pratinjau bisa dibuka dengan menempelkan
isi file ke https://editor.swagger.io.

## Shared State antaragen (TASK-106)

`apps/agent-service/models/state.py` mendefinisikan kontrak Pydantic yang
dipakai bersama oleh agen LangGraph: `ExtractedEntities`,
`VerificationResult`, `RiskAssessmentState`, `ProposedAction`, dan
`AgentSharedState` (SDD:174-212), ditambah `EvidenceItem`, `Classification`,
serta enum `RiskLevel` dan `ApprovalStatus` dari PRD:177-212. Semua model
menolak field yang tidak dikenal (`extra="forbid"`) agar typo agen gagal
lebih awal.

Field `version` (default `v1.0`, format `vX.Y`) menopang versi state saat
bukti susulan menaikkan laporan ke `v1.1` (SRS:345). Batas `score` 0–100,
`confidence` 0–1, dan enum status selaras dengan constraint migrasi
TASK-104. Aksi `GENERATE_REPORT`, `GENERATE_REPORT_AND_BLACKLIST`, dan
`COMMUNITY_BLACKLIST` tidak boleh `requires_approval=False` (BR-04).

Agen mengembalikan partial dictionary; `state.apply_update(patch)`
menghasilkan objek baru yang tervalidasi tanpa memutasi state lama
(SRS:331).

```bash
cd apps/agent-service
.venv/bin/python -m unittest discover -s tests -v
```

Delapan test stdlib meng-cover default, enum/batas, aturan approval,
penolakan field asing, format versi, `apply_update`, dan round-trip JSON.
Saat TASK-106 dikerjakan `main.py` dan `requirements.txt` tidak disentuh;
keduanya diperbarui di TASK-201.

## DAG engine LangGraph (TASK-201)

`apps/agent-service/graph/dag.py` menyusun graph berdasarkan topologi
SDD:216-242: `orchestrator` → (`evidence_ocr` bila ada bukti
gambar/PDF/DOCX, jika tidak `verification`) → `classification_risk` →
`conflict_resolver` (bila kontradiksi terdeteksi, ditambahkan di TASK-202)
→ `response_mitigation` → `hitl_gate` → (`report_generator` atau
`audit_log_cancel`) → END. `interrupt_before=["hitl_gate"]` menahan
eksekusi sampai keputusan `APPROVED`/`MODIFIED` atau `REJECTED` di-update
ke state lewat LangGraph `update_state`.

Node-node masih berupa kerangka deterministik: OCR/parser, threat lookup,
scoring risiko, dan PDF menyusul di TASK-204–209. `response_mitigation`
hanya membuat satu draf `GENERATE_REPORT` dengan `requires_approval=true`
agar gate bisa diuji tanpa LLM. `thread_id` wajib diisi sebelum invoke.

Graph dikompilasi di startup FastAPI melalui lifespan dan disimpan di
`app.state.graph`; tidak ada route publik baru, jadi `docs/openapi.yaml`
tidak berubah. Checkpointer default adalah `MemorySaver` dengan serializer
yang meng-allowlist tipe state projekt — TASK-203 akan menggantinya dengan
PostgreSQL checkpointer memakai `checkpoint_serde()` yang sama.

Versi baru di `requirements.txt`: `langgraph==1.3.3` beserta dependency
`langchain-core`, `langgraph-checkpoint`, `langgraph-prebuilt`, dan
`langgraph-sdk`.

```bash
cd apps/agent-service
.venv/bin/python -m unittest discover -s tests -v
```

Pada TASK-201 total test berjumlah 15: 8 test state TASK-106 + 7 test graph
(topologi, `thread_id`, routing bukti, pause/resume approve, pause/resume
reject, dan wiring FastAPI via `TestClient`).

## Orchestrator & conflict resolver (TASK-202)

`apps/agent-service/graph/orchestrator.py` menggantikan routing sederhana
TASK-201. `decide_route(state)` kini memeriksa metadata dan entitas:
bukti `image/*`, PDF, atau DOCX mengarah ke `evidence_ocr` (prioritas
karena OCR menjadi input verification di SDD:221-226); URL atau
nomor rekening/HP dari `extracted_entities`/pola ringan di `raw_text`
mengarah langsung ke `verification`; tanpa sinyal tetap ke `verification`
sesuai graceful degradation PRD:236. Tidak ada LLM/tool call di sini —
OCR dan threat lookup tetap milik TASK-204/206.

Keputusan disimpan di `AgentSharedState` sebagai `routing_decision` dan
`routing_reason` oleh `orchestrator_node`, sehingga tercatat di checkpoint
dan bisa dipakai SSE/audit (FSD:89-99).

`apps/agent-service/graph/conflict.py` menambahkan node `conflict_resolver`
di antara `classification_risk` dan `response_mitigation`. Sesuai
SRS:333-341, bila verifikasi teknis menemukan domain blacklist sementara
klasifikasi teks menyatakan netral, node ini menaikkan risk level ke
`HIGH` (skor minimal 61), menurunkan confidence (maksimal 0,5), menambah
indikator blacklist, dan menulis catatan transparan ke ringkasan kasus.
Node bersifat idempoten lewat flag `conflict_resolved`.

Incremental re-investigation v1.1 (SRS:343-347) belum dikerjakan di sini
karena state belum memiliki penanda “bukti baru”; menyusul bersama
queue/SSE di TASK-302/303.

Saat TASK-202 suite berjumlah **30 test**: 8 state + 7 graph + 8
orchestrator + 7 conflict resolver. `main.py` dan `requirements.txt`
diperbarui lagi di TASK-203; `docs/openapi.yaml` tidak berubah.

## Checkpointer PostgreSQL (TASK-203)

`apps/agent-service/graph/checkpointer.py` memilih saver saat startup:

| `CHECKPOINTER_MODE` | Perilaku |
|---|---|
| `auto` (default) | Coba `DATABASE_URL`; gagal → `MemorySaver` + warning |
| `postgres` | Wajib Postgres; gagal → fail-fast |
| `memory` | Paksa in-memory untuk test ringan |

Mode fallback memang tidak persisten, oleh karena itu produksi sebaiknya
menetapkan `CHECKPOINTER_MODE=postgres`. Fallback tetap teramati lewat
`GET /health`, yang kini mengembalikan:

```json
{
  "status": "ok",
  "service": "agent-service",
  "checkpointer": {
    "mode": "postgres",
    "persistent": true,
    "host": "127.0.0.1:5432",
    "error": null
  }
}
```

Field tersebut backward-compatible; `/health` tidak tercantum di
`docs/openapi.yaml`, jadi spec tidak perlu diubah. Warning startup hanya
mencatat host, bukan password DSN.

`PostgresSaver.setup()` membuat `checkpoints`, `checkpoint_blobs`, dan
`checkpoint_writes` (SDD:64 menyebut dua tabel pertama; versi library
terbaru menambah tabel writes). Semua memakai serializer allowlist yang
sama dengan state model proyek, sehingga tidak ada warning deserialisasi.

Checkpointer dipilih di lifespan `main.py` dan disimpan di
`app.state.checkpointer`; `build_graph(checkpointer=None)` tetap
`MemorySaver` agar test lama tidak memerlukan database. Test integrasi
menggunakan thread ID unik dan membersihkan row via `delete_thread`.

Dependency baru: `langgraph-checkpoint-postgres==3.3.0`, `psycopg==3.3.10`,
`psycopg-binary==3.3.10`, dan `psycopg-pool==3.3.4`.

```bash
cd apps/agent-service
.venv/bin/python -m unittest discover -s tests -v
```

Saat TASK-203 total test berjumlah **38**: 30 sebelumnya + 8 test
checkpointer (mode, fallback, fail-fast, tabel, persistensi lintas instance,
resume, dan health). `.env` lokal sudah memuat `DATABASE_URL` dev dan
`CHECKPOINTER_MODE=auto`; keduanya gitignored.

## OCR/Vision tool Gemini (TASK-204)

`apps/agent-service/tools/ocr_vision_tool.py` mengimplementasikan `@tool`
`ocr_vision_tool(image_path: str) -> dict` sesuai kontrak SDD:314-339. Tool
membaca gambar dengan Pillow, mengirim prompt JSON ke Gemini Flash Vision,
lalu memvalidasi hasil dengan Pydantic sebelum mengembalikan
`bank_accounts`, `phone_numbers`, `urls`, `names`, dan `extracted_text`.

Ada satu deviasi yang disengaja dari cuplikan SDD: SDK lama
`google-generativeai` sudah **end-of-life** sejak 30 November 2025 dan model
`gemini-1.5-flash` sudah retired. Kode memakai `google-genai==3.10.0`
dengan `GEMINI_MODEL=gemini-3.8-flash`. Tanda tangan tool, prompt lima kunci,
format error, dan alur `extracted_text → raw_text` tetap mengikuti SDD.
`names` ditambahkan ke `ExtractedEntities` sebagai field opsional
(default `[]`) untuk nama pemilik rekening/kontak **atau** nama bank; ini
merupakan tambahan di luar PRD:185-190 dan tetap kompatibel dengan checkpoint
lama.

Respons diminta dalam JSON schema terstruktur, tetapi parser tetap menerima
fence ` ```json ` dan teks tambahan setelah objek JSON. Kegagalan (API key
kosong, berkas tak terbaca, payload salah tipe, atau Gemini error)
mengembalikan dict bertanda `error` dengan list kosong — tidak melempar
exception (SDD:338-339). `GEMINI_MAX_RETRIES=3` berarti **3 attempt total**
(initial + 2 retry) dengan backoff `0,5s` dan `1s`; `GEMINI_TIMEOUT_SECONDS`
turun ke `8`, sehingga worst case ≈ 25,5 detik dan masih masuk batas
PRD:228 (30 detik).

`evidence_ocr_node()` di `graph/dag.py` memanggil tool untuk bukti
`image/*`; PDF/DOCX kini ditangani oleh `document_parser_tool` (TASK-205).
Hasil dari beberapa berkas digabung dengan dedupe urutan, `raw_text`
digabung, dan kegagalan dicatat ke `error_log` tanpa menghentikan graph.

Soal biaya: `gemini-3.8-flash` memiliki Free Tier di Gemini API, namun
rate limit lebih rendah dan konten dapat dipakai Google untuk perbaikan
produk. Paid Tier saat ini `$0.75`/`$3.75` per 1M token input/output sampai
31 Desember 2026, lalu `$1.50`/`$7.50` mulai 1 Januari 2027.

PII redaction (FSD:75) masih menjadi TASK-401. Saya menyisipkan hook
`prepare_image()` yang sekarang no-op, jadi gambar masih dikirim apa adanya
sampai task tersebut. Smoke test live sengaja dipisah dari suite dan tidak
dijalankan saat implementasi agar tidak memakai API key sungguhan:

```bash
PULIH_LIVE_GEMINI=1 .venv/bin/python scripts/smoke_ocr.py
```

Script itu memakai gambar sintetis dan hanya mencetak jumlah entitas, bukan
nilai sensitif maupun API key.

Dependency baru: `google-genai==3.10.0`, `pillow==13.0.0`,
`cryptography==46.0.7` (wheel; versi terbaru butuh build Rust di mesin ini),
`google-auth==2.63.7`, `tenacity==9.1.4`, dan transitivesnya. `.env.example`
kini memakai `gemini-3.8-flash`/timeout `8`; variabel Supabase tidak
diubah. Suite saat itu berjumlah **49 test**: 9 state + 7 graph + 8
orchestrator + 7 conflict resolver + 8 checkpointer + 7 OCR tool + 3 OCR
node. `main.py`, `docs/openapi.yaml`, `specs/`, dan backend tidak disentuh
di task ini.

## Document parser PDF/DOCX (TASK-205)

`apps/agent-service/tools/document_parser_tool.py` mengimplementasikan
`@tool document_parser_tool(file_path: str, mime_type: str = "") -> dict`
sesuai kontrak SRS:279-285. SDD tidak memberi signature khusus untuk tool
ini, jadi polanya mengikuti `ocr_vision_tool` (TASK-204) dengan satu
perbedaan penting: parsing **lokal dan deterministik**, tanpa Gemini, retry,
atau pengiriman data ke API eksternal.

Tool mengembalikan superset dari kontrak SRS:
`raw_text`, `metadata`, `structural_warnings`, plus `bank_accounts`,
`phone_numbers`, `urls`, `names`, dan `extracted_text` (alias `raw_text`).
Superset ini dipilih supaya `evidence_ocr_node()` bisa memakai satu jalur
penggabungan `ExtractedEntities` untuk gambar maupun dokumen. Nomor HP
tidak ikut dihitung sebagai nomor rekening; `names` hanya diambil dari label
eksplisit seperti `Nama:` / `Bank:` atau `author` yang tampak seperti nama,
bukan dari NER heuristics.

Metadata PDF berisi `page_count`, `title`, `author`, `producer`, dan
`encrypted`; metadata DOCX berisi `paragraph_count`, `table_count`, `author`,
`title`, `created`, dan `modified`. Metadata dikembalikan tool dan diuji,
tetapi **tidak ditambahkan ke `AgentSharedState`** supaya kontrak state dan
checkpoint tidak berubah di task ini. Structural warning yang dikenal:
`no_text_layer`, `encrypted_pdf_empty_password`, `partial_extraction`,
`empty_document`, `oversized_file`, dan `unsupported_type`.

`evidence_ocr_node()` sekarang mendispatches bukti: `image/*` ke
`ocr_vision_tool`, PDF/DOCX ke `document_parser_tool`, sisanya (termasuk
TXT) dilewati. Warning dicatat ke `error_log` dengan prefix
`document_warning:`, error tetap dicatat dengan prefix path berkas. Nama
node `EVIDENCE_OCR` tidak diubah agar topologi TASK-201/202 dan ERD:151
tetap konsisten.

PDF hasil scan yang tanpa text layer **tidak** di-OCR otomatis; tool hanya
memberi warning `no_text_layer`. Fallback butuh render halaman dan dependency
baru, serta berisiko melewati batas 10 detik PRD:226. Hook
`prepare_document()` sudah disiapkan sebagai seam redaction TASK-401,
tetapi saat ini masih no-op.

Dependency baru: `pypdf==7.4.0`, `python-docx==1.2.0`, dan `lxml==6.2.1`.
Tidak ada perubahan `.env`/`.env.example`, `main.py`, `docs/openapi.yaml`,
`specs/`, atau backend. Suite sekarang **59 test**: 9 state + 7 graph + 8
orchestrator + 7 conflict resolver + 8 checkpointer + 7 OCR tool + 4 OCR
node + 9 document parser.

## Threat lookup URL & blacklist (TASK-206)

`apps/agent-service/tools/threat_lookup_tool.py` mengimplementasikan
`@tool threat_lookup_tool(entity_type: str, entity_value: str) -> dict`
sesuai SDD:341-368. Alias yang diterima: `url`, `bank_account`/`account`, dan
`phone`/`phone_number`. Hasil mengikuti SRS:287-293:
`entity`, `source`, `is_blacklisted`, `threat_score`, `category`, dan
`report_count`; field `error` hanya muncul saat graceful degradation.

URL dicek ke **Google Safe Browsing Lookup API v4**
(`threatMatches:find`) memakai `requests` yang sudah ada — tidak ada dependency
Python baru. Threat types yang dipakai: `MALWARE` dan
`SOCIAL_ENGINEERING`, platform `ANY_PLATFORM`. Env baru di `.env.example`:
`GOOGLE_SAFE_BROWSING_API_KEY`, `SAFE_BROWSING_TIMEOUT_SECONDS=8`, dan
`SAFE_BROWSING_MAX_RETRIES=3` (3 attempt total, backoff `0,5s`/`1s`).

Rekening dan nomor HP dicek ke tabel `blacklist_entries`. Karena skema di
SDD tidak memuat tabel ini meski SDD:361 mereferensikan model `Blacklist`,
saya menambah migration backend
`0001_01_01_000009_create_blacklist_entries_table.php` dengan kolom
`entity_type`, `entity_value`, `scam_category`, `report_count`, dan constraint
unique `(entity_type, entity_value)`. Tool mengaksesnya lewat `DATABASE_URL`
dengan `psycopg`. Nomor dinormalisasi sebelum query: tanda baca dibuang dan
`+62…` diubah ke `0…`, mengikuti FSD:95 bahwa HP juga ikut lookup blacklist.

Skor mengikuti SDD: `0.95`/`Phishing Link` untuk URL malicious,
`0.05`/`Clean` untuk URL yang terverifikasi aman, `1.0` untuk rekening/HP
blacklisted dengan kategori dari DB, dan `0.0`/`Unreported` bila tidak
ditemukan. Bedakan **`Clean`** (sudah diverifikasi aman) dengan
**`Unverified`** (API key/DB gagal atau tabel belum ada): yang terakhir
ber-skore `0.0`, membawa `error`, dan tetap dilog — tidak crash. `report_count`
diambil dari DB; untuk Safe Browsing bernilai `0` karena API tidak menyediakan
jumlah laporan komunitas.

`verification_node()` di `graph/dag.py` kini mengisi `verification_results`
dari `urls`, `bank_accounts`, dan `phone_numbers`. Entitas yang sudah ada
di hasil verifikasi dilewati supaya resume checkpoint tidak mengulang lookup
eksternal. Error dicatat ke `error_log` dengan prefix `verification_error:`.
`conflict.py` tidak diubah karena `source` `safe_browsing`/`blacklist_db`
dan `is_blacklisted` sudah sesuai.

`.env` lokal tidak disentuh; hanya `.env.example` yang diperbarui. `specs/`,
`main.py`, `docs/openapi.yaml`, dan dependency Python tidak berubah. Satu-satunya
perubahan backend adalah migration blacklist di atas.

## Classification & Risk Analysis (TASK-207)

`apps/agent-service/graph/risk_analysis.py` mengisi
`classification_risk_node()` di `graph/dag.py`. Skor 0–100 dihitung
deterministik: **70 poin** untuk temuan teknis `verification_results`
(is_blacklisted) dan **maksimal 30 poin** dari aturan keyword teks — persis
mewujudkan BR-03 (FSD:267) bahwa bukti faktual berbobot 70%. Level mengikuti
FSD:111-119: `0-25 LOW`, `26-60 MEDIUM`, `61-100 HIGH`, dan `UNDETERMINED`
bila tidak ada bukti teknis maupun indikator teks.

Kategori classification memakai slug stabil: `phishing`, `fake_transfer`,
`investment_scam`, `malicious_apk`, `netral`, `UNKNOWN` (SRS:251). Label
manusia muncul di `indicators`, misalnya "Nomor … masuk blacklist (Fake
Transfer, 5 laporan)" dan "Pesan meminta kode OTP/kata sandi atau login"
(FSD:121). `confidence` dihitung terpisah dari `score` (PRD:119): 0.9 untuk
blacklist, 0.85 untuk verifikasi konklusif, 0.6 untuk indikator teks, 0.2
bila hanya ada teks, 0.0 bila kosong. Hasil `Unverified` dari TASK-206 tidak
dianggap aman — tetap jadi indikator "belum terverifikasi" dan `UNDETERMINED`.

Node **tidak memanggil Gemini/API/DB** dan tidak menambah dependency, env var,
atau field state baru. Classification yang sudah ada sengaja dipertahankan
supaya conflict resolver (SRS:341) masih mendeteksi `netral` vs domain
blacklist; risk assessment yang sudah terisi tidak dihitung ulang (idempoten
saat resume checkpoint). `graph/conflict.py`, `models/state.py`, backend,
`main.py`, dan `docs/openapi.yaml` tidak diubah.

Suite setelah TASK-207 berjumlah **84 test**: 9 state + 7 graph + 8
orchestrator + 7 conflict resolver + 8 checkpointer + 7 OCR tool + 4 OCR node
+ 9 document parser + 9 threat lookup + 4 verification node + 12 risk analysis.

## HITL approval gate & endpoint keputusan (TASK-208)

`interrupt_before=[HITL_GATE]` sebenarnya sudah aktif sejak TASK-201; TASK-208
melengkapi semantiknya. `graph/hitl.py` berisi helper murni untuk tiga
keputusan SRS:225 — `APPROVED`, `REJECTED`, `MODIFIED` — termasuk validasi
BR-04 (aksi berisiko tidak boleh `requires_approval=False`), `approval_id()`
deterministik untuk event `hitl_approval_required` (SDD:287), dan merge JSON
`user_feedback` ke payload aksi saat `MODIFIED` (OpenAPI:379).

`response_mitigation_node()` kini menyusun draf nyata: `GENERATE_REPORT`,
atau `GENERATE_REPORT_AND_BLACKLIST` bila ada rekening/HP yang masuk blacklist
dari TASK-206. Semua draf memuat `report_id`, `risk_score`, `risk_level`, dan
daftar entitas. `hitl_gate_node()` mencatat `hitl_decision:` ke `error_log`,
sedangkan `audit_log_cancel_node()` menulis `hitl_rejected:` sekali saat
penolakan. Keduanya idempoten untuk resume checkpoint.

`main.py` menyediakan `POST /api/v1/investigations/{report_id}/approve`
sesuai SDD:290-310: body `approval_id`, `decision`, opsional `user_feedback`;
respons 200 + `investigation_status: processing` setelah `graph.update_state`
dan `graph.invoke(None, ...)`. Error: 404 thread tidak ada, 409 sudah diputus /
`approval_id` tidak cocok, 422 decision invalid atau field asing. **Agent
service memakai `report_id` sebagai `thread_id` LangGraph** (SDD:202) — konvensi
ini dipakai endpoint approve. Tidak ada registry in-memory yang hilang saat
restart.

Tulisan ke tabel `approvals` sengaja **belum** dilakukan: `approvals.investigation_id`
adalah FK UUID yang belum tersedia di shared state. `approval_record()` di
`graph/hitl.py` menjadi seam bagi TASK-302/Laravel untuk menyimpan keputusan
tanpa mengubah graph. Frontend (TASK-307) dan SSE (TASK-303) juga tidak
disentuh. Tidak ada dependency/env/field state baru; `specs/` dan
`docs/openapi.yaml` tidak berubah. Versi FastAPI naik ke `0.4.0`.

Suite setelah TASK-208 berjumlah **106 test**: 84 sebelumnya + 14 HITL helper
+ 8 endpoint approve. Semua dijalankan offline tanpa API/DB call nyata.

## Report Generator Agent & PDF laporan resmi (TASK-209)

`tools/pdf_report_tool.py` mengimplementasikan kontrak SRS:295-301:
`pdf_report_tool(investigation_state)` menghasilkan `pdf_file_path`,
`download_url`, dan `checksum` SHA-256. Isi dokumen mengikuti PRD:141 dan
FSD:157-162: identifikasi laporan, ringkasan, temuan bukti (entitas + hasil
verifikasi + berkas), penilaian risiko (skor/level/confidence/indikator), dan
log persetujuan (keputusan + catatan pengguna). Semua teks di-escape sebelum
diberikan ke ReportLab agar tidak menjadi markup.

`reportlab==5.1.3` ditambahkan ke `requirements.txt` dan dipakai lewat Platypus
(`SimpleDocTemplate`, `Paragraph`). PDF ditulis ke
`apps/agent-service/storage/reports/<report_id>.pdf` yang sudah di-gitignore.
`download_url` diisi kontrak `/api/v1/reports/{report_id}/download`
(OpenAPI:263); endpoint unduh berauth dan private storage tetap menjadi bagian
gateway Phase 4 (TASK-501/502), jadi tidak ada endpoint publik yang
membocorkan PII sekarang.

Satu field additive ditambahkan ke `AgentSharedState`: `pdf_checksum`
(SRS:299). `report_generator_node()` kini memanggil tool, menyimpan
`pdf_report_url` + `pdf_checksum`, dan menulis `pdf_generated:` ke `error_log`.
Node idempoten bila URL sudah ada. **BR-04 ditegakkan di tool**: tanpa status
`APPROVED`/`MODIFIED` _dan_ jejak `hitl_decision:` di audit trail, tidak ada
berkas yang dibuat — node hanya mencatat `pdf_report_error:`. Kegagalan render
juga degradasi, tidak menggagalkan graph.

Test baru: 11 test tool + 4 test node/end-to-end, semuanya offline (render
dipatch ke direktori sementara; `pypdf` hanya membaca berkas lokal). Alur
`approve → PDF` diuji sampai state akhir. Suite sekarang **121 test**. `specs/`,
OpenAPI, backend, frontend, dan `.env` tidak berubah. Versi FastAPI tetap
`0.4.0`.

## SSE progres agen real-time (TASK-303)

`GET /api/v1/investigations/{report_id}/stream` di `main.py` menyediakan
Server-Sent Events sesuai SDD:273-288 dan OpenAPI:338-412: wajib
`Accept: text/event-stream`, header `Cache-Control: no-cache` dan
`X-Accel-Buffering: no`, 406 bila Accept salah, 404 bila laporan belum ada di
checkpointer/broker. `Last-Event-ID` dipakai untuk replay event yang terlewat
saat koneksi putus; keepalive `: keepalive` dikirim tiap 15 detik, dan stream
ditutup setelah `Pipeline completed`/`failed` (tetap terbuka saat
`hitl_approval_required`).

`graph/events.py` berisi `SSEBroker` (publish thread-safe, history ber-ID
monotonik, subscriber per `report_id`) dan `run_graph_with_events()`. Fungsi
terakhir memakai `graph.stream(..., stream_mode="updates")` bila tersedia dan
**fallback ke `graph.invoke()`** bila tidak (menjaga test TASK-302 tetap hijau).
Nama node internal diterjemahkan ke nama SDD (`Evidence_OCR_Agent`,
`Verification_Agent`, `Classification_Risk_Agent`, `Response_Mitigation_Agent`,
`Report_Generator_Agent`, dst.); event `Verification_Agent` membawa
`threat_found`, dan interrupt diterjemahkan ke `hitl_approval_required`.
Karena `updates` dipancarkan sesudah node selesai, hanya ada satu
`agent_status: running` saat pipeline mulai/di-resume, lalu `completed` per
node — tidak mengklaim `running` untuk node yang belum benar-benar berjalan.
`worker.py` dan endpoint `/approve` memakai emitter yang sama sehingga progress
initial maupun pasca-persetujuan masuk ke stream yang sama.

**Mode transport:**
- Default: in-process `SSEBroker` (offline, tanpa Redis tambahan).
- `PULIH_SSE_REDIS=1`: `worker.py` standalone mempublikasikan event ke channel
  Redis (`REDIS_SSE_CHANNEL`, default `pulih:sse:events`), lalu listener async
  di lifespan FastAPI meneruskannya ke broker lokal. Ini menjembatani proses
  worker dan API yang terpisah.
- `PULIH_EMBED_WORKER=1`: menjalankan worker di thread dalam proses FastAPI
  (dev), memakai `broker.publish_callback()` langsung.

Autentikasi JWT/RBAC **belum** dipasang di agent-service; OpenAPI menandakan
`bearerAuth` global yang karena itu tetap menjadi tanggung jawab gateway
Laravel di Phase 4 (TASK-501/502). Path SSE sengaja identik agar frontend
TASK-306/307 tidak perlu mengubah URL saat beralih ke gateway. Selama itu,
endpoint ini hanya untuk lokal (`127.0.0.1`), bukan ekspos publik.

Test baru: 11 event/broker + 6 endpoint SSE, semuanya offline. Suite sekarang
**142 test**. `specs/`, OpenAPI, backend, frontend, dan `.env` tidak berubah.
Versi FastAPI naik ke `0.5.0`. Belum di-commit.

## Landing Page & Dashboard Pengguna (TASK-304)

Frontend `apps/frontend` disesuaikan dengan `specs/design.md` v3.0 (token
`logo.png`: `#0E152D`, `#16203B`, `#233154`, `#37A1D9`, `#30A479`) dan
FSD §3.1:

- Landing page `/`: Hero visi PULIH, CTA "Mulai Pelaporan Insiden", bagian
  transparansi Multi-Agent AI & Human-in-the-Loop Approval, serta catatan
  penyensoran PII. Tidak menjanjikan fitur yang belum tersedia.
- Dashboard `/dashboard`: 4 stat card (Total, Diproses, Menunggu Persetujuan,
  Selesai) dan daftar laporan (tabel padat desktop + card list mobile) dengan
  Nomor Tiket, Judul/Kategori, Tanggal, Status badge berwarna, dan Skor Risiko.
- Layout adaptif: `DesktopSidebar`, `AppHeader`, `MobileBottomNav` dengan
  CTA gradasi blue→green serta `themeColor` `#0E152D` dan PWA manifest.
- Komponen dasar bergaya Shadcn (`Button`, `Card`, `Badge`) memakai
  `cva` + `Slot` + `cn()`, logo `public/logo.png` dan `ShieldIcon` SVG.
  `logo.png` diproses menjadi PNG RGBA transparan (latar putih dihapus dari
  tepi, margin kosong dipangkas, 512×512) agar menyatu dengan `#0E152D`;
  `PulihLogo` memakai ukuran default 48px di header/sidebar.
- Data memanggil `GET /api/v1/reports` nyata dengan `Authorization: Bearer`
  dari `localStorage` (`pulih_token`). Karena `ReportResource` belum mengirim
  `risk_score`, kolom Skor Risiko jujur menampilkan "Belum dinilai"; empty dan
  error state tidak memakai data dummy.
- Dependency baru frontend: `lucide-react`, `tailwindcss-animate`, `clsx`,
  `tailwind-merge`, `class-variance-authority`, `@radix-ui/react-slot`.

Validasi offline: `npx tsc --noEmit`, `npm run lint`, `npm run build` bersih.
Tidak ada route stub untuk TASK-305+; `specs/`, agent-service, backend, dan
`.env` tidak berubah. Belum di-commit.
