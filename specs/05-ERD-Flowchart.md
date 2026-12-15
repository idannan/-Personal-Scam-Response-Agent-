ENTITY RELATIONSHIP DIAGRAM (ERD) & FLOWCHART SYSTEM

Nama Produk: PULIH (Agentic Digital Incident Response Platform)Versi: 1.0Tanggal: 13 Desember 2026Konteks: Software Development Tech League Competition Project

1. ENTITY RELATIONSHIP DIAGRAM (ERD)

1.1 Diagram Konseptual (Mermaid ERD)

erDiagram
    USERS ||--o{ REPORTS : "creates (1:N)"
    REPORTS ||--o{ EVIDENCES : "contains (1:N)"
    REPORTS ||--o{ INVESTIGATIONS : "triggers (1:N)"
    REPORTS ||--o{ RISK_ASSESSMENTS : "has (1:N)"
    INVESTIGATIONS ||--o| RISK_ASSESSMENTS : "generates (1:1)"
    REPORTS ||--o{ APPROVALS : "requires (1:N)"
    INVESTIGATIONS ||--o{ APPROVALS : "evaluates (1:N)"
    REPORTS ||--o{ AUDIT_LOGS : "records (1:N)"

    USERS {
        uuid id PK
        string name
        string email
        string password_hash
        string role
        timestamp created_at
        timestamp updated_at
    }

    REPORTS {
        uuid id PK
        string ticket_number UK
        uuid user_id FK
        string title
        string category
        string description
        timestamp incident_date
        string status
        string version
        timestamp created_at
        timestamp updated_at
    }

    EVIDENCES {
        uuid id PK
        uuid report_id FK
        string file_name
        string file_path
        string file_type
        string mime_type
        bigint file_size_bytes
        string sha256_hash
        text extracted_text
        timestamp created_at
    }

    INVESTIGATIONS {
        uuid id PK
        uuid report_id FK
        string thread_id UK
        string current_node
        string execution_status
        text error_message
        timestamp started_at
        timestamp completed_at
    }

    RISK_ASSESSMENTS {
        uuid id PK
        uuid report_id FK
        uuid investigation_id FK
        int risk_score
        string risk_level
        float confidence_score
        jsonb risk_indicators
        text summary
        timestamp created_at
    }

    APPROVALS {
        uuid id PK
        uuid report_id FK
        uuid investigation_id FK
        string proposed_action_type
        jsonb proposed_action_payload
        string status
        text user_feedback
        timestamp decided_at
        timestamp created_at
    }

    AUDIT_LOGS {
        uuid id PK
        uuid report_id FK
        string actor_type
        string actor_id
        string action
        jsonb payload
        timestamp created_at
    }

1.2 Rincian Kardinalitas & Relasi Antar-Tabel

USERS ke REPORTS (1 to N): Satu pengguna dapat membuat banyak laporan insiden, namun satu laporan hanya dimiliki oleh satu pengguna.

REPORTS ke EVIDENCES (1 to N): Satu laporan insiden dapat menampung multiple berkas bukti (screenshot, PDF, URL).

REPORTS ke INVESTIGATIONS (1 to N): Satu laporan dapat memicu beberapa sesi investigasi agen (misal saat terjadi incremental re-investigasi v1.0 ke v1.1).

INVESTIGATIONS ke RISK_ASSESSMENTS (1 to 1): Setiap satu sesi investigasi agen yang berhasil akan menghasilkan tepat satu ringkasan penilaian risiko.

INVESTIGATIONS ke APPROVALS (1 to N): Setiap sesi investigasi yang merekomendasikan aksi kritis dapat mencatat satu atau lebih rincian draf persetujuan Human-in-the-Loop.

REPORTS ke AUDIT_LOGS (1 to N): Seluruh jejak aktivitas insiden dicatat secara immutable di tabel audit log.

2. FLOWCHART ALUR UTAMA SISTEM (END-TO-END SYSTEM FLOW)

flowchart TD
    A[Pengguna Login & Masuk PWA] --> B[Buat Laporan Insiden Baru]
    B --> C[Isi Form & Unggah Bukti Multimodal]
    C --> D[Laravel API: Validasi File & Generate Checksum SHA-256]
    D --> E[PII Redaction Engine: Sensor Data Sensitif NIK/CVV]
    E --> F[Simpan Meta & Publish Job ke Redis Queue]
    F --> G[Python Worker: Trigger LangGraph State Machine]
    G --> H{Apakah Perlu Tool Calling?}
    H -- Ya --> I[Eksekusi Tools: OCR / Safe Browsing / Blacklist DB]
    H -- Tidak --> J[Classification & Risk Analysis Agent]
    I --> J
    J --> K[Hitung Risk Score & Rincian Indikator Ancaman]
    K --> L[Response Agent: Susun Draf Aksi Mitigasi]
    L --> M{Apakah Aksi Berisiko Tinggi?}
    M -- Ya --> N[LangGraph Interrupt Gate: State Paused]
    N --> O[Push SSE Stream ke Frontend: Status Awaiting Approval]
    O --> P[Frontend: Tampilkan Human Approval UI Card]
    P --> Q{Keputusan Pengguna}
    Q -- Approve --> R[Resume LangGraph State & Eksekusi Aksi]
    Q -- Reject --> S[Batalkan Aksi Eksternal & Record Audit Log]
    R --> T[Report Generator Agent: Kompilasi Dokumen PDF]
    S --> U[Selesai - Status Completed / Action Cancelled]
    T --> V[Simpan PDF ke Object Storage & Status Completed]
    V --> W[Pengguna Unduh Laporan PDF Resmi]

3. FLOWCHART DETAIL MULTI-AGENT AI ENGINE (LANGGRAPH DAG FLOW)

flowchart TB
    subgraph Input_Phase [1. Inisialisasi Shared State]
        Start([Start State Thread]) --> Node_Orchestrator[Orchestrator Agent Node]
    end

    subgraph Processing_Phase [2. Pemrosesan Bukti & Tool Calling]
        Node_Orchestrator --> Condition_Evidence{Conditional Routing: Jenis Bukti?}
        Condition_Evidence -- Gambar / PDF / DOCX --> Node_Evidence[Evidence & OCR Agent Node]
        Condition_Evidence -- URL / Teks Direct --> Node_Verification[Verification Agent Node]
        Node_Evidence -->|Hasil OCR & Ekstraksi Entitas| Node_Verification

        Node_Verification -->|Tool: Safe Browsing API| Tool_1[Safe Browsing Lookup]
        Node_Verification -->|Tool: Blacklist DB| Tool_2[Database Blacklist Query]
        Tool_1 --> Node_Verification
        Tool_2 --> Node_Verification
    end

    subgraph Reasoning_Phase [3. Reasoning & Assessment]
        Node_Verification -->|Updated Shared State| Node_Risk[Classification & Risk Analysis Node]
        Node_Risk -->|Hitung Risk Score 0-100 & Indicators| Node_Response[Response & Mitigation Agent Node]
    end

    subgraph HITL_Phase [4. Human-in-the-Loop Gate]
        Node_Response --> HITL_Gate{LangGraph Interrupt Gate}
        HITL_Gate -->|POST /approve| User_Decision{Keputusan Pengguna}
        User_Decision -- APPROVED --> Node_Report[Report Generator Agent Node]
        User_Decision -- REJECTED --> Node_Audit[Cancel & Audit Log Node]
    end

    subgraph Output_Phase [5. Generasi Deliverable]
        Node_Report -->|Call PDF Tool| Tool_PDF[PDF Report Tool]
        Tool_PDF --> End_State([Completed State / Download PDF])
        Node_Audit --> End_State
    end

Document end.