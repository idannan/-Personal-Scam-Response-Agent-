# MyPulih

Aplikasi pendamping respons korban penipuan online — membantu mencatat
kejadian, menyimpan bukti, dan menelusuri langkah tindak lanjut secara
terstruktur.

> Status: monorepo terinisialisasi (TASK-101) — scaffold ketiga aplikasi.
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
