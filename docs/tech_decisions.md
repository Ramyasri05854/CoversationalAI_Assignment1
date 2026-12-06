# Technology Decision Table (Group 69 — Phase I)

| Component | Choice | Alternatives Considered | Rationale & Trade-Offs |
| :--- | :--- | :--- | :--- |
| Backend API | FastAPI + Uvicorn | Flask, CLI-only | Clean typed request/response schemas and auto-generated OpenAPI docs; lightweight for local/Colab/Prayogshala runs. |
| Persistence | SQLite | In-memory dict, PostgreSQL | Zero-server local file persistence suitable for Phase I reproducibility; easy to inspect and reset during tests. |
| Dialogue & Gating | Rule/slot manager + deterministic gatekeeper | Pure LLM prompt without DB gating | Prevents false completion claims when records or inspections are missing; deterministic and testable in Colab/Prayogshala. |
