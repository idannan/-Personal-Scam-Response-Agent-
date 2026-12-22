# PULIH Agent Service (FastAPI)

Agent orchestration engine per `specs/03-SDD.md`: FastAPI + LangGraph
(Multi-Agent State Machine, tool calling, Google Gemini 1.5). Scaffold
TASK-101 hanya menyediakan endpoint health; LangGraph diimplementasikan
mulai TASK-201.

## Menjalankan (lokal)

```bash
cd apps/agent-service
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
# verifikasi: curl http://127.0.0.1:8000/health
# -> {"status":"ok","service":"agent-service",...}

# menjalankan worker consumer Redis Queue (TASK-302):
REDIS_URL=redis://127.0.0.1:6379/0 \
REDIS_INVESTIGATION_QUEUE=pulih:queue:investigations \
python worker.py
```
