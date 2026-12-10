# Group 69 — Railway Heritage Rolling-Stock Restoration Coordinator (Phase I)

Conversational AI coordinator for **S1-26_AIMLCZG521 (Conversational AI)** built with **Python**, **FastAPI**, and **SQLite**. It tracks rolling-stock restoration components, work stages, historical records, and inspection findings, and blocks stage completion when required records or passed inspection checks are missing.

## Architecture Overview
- `src/db.py`: SQLite schema initialization, synthetic seed data, session state storage, and action audit logging.
- `src/restoration_service.py`: Stage-completion gatekeeper, record/check logging, and action status reporting (`SUCCESS`, `SIMULATED`, `FAILED`, `PENDING_APPROVAL`).
- `src/dialogue_manager.py`: Multi-turn session slot tracking (`active_component_id`, `active_stage`, pending clarifications) and intent routing.
- `src/api.py`: FastAPI REST endpoints (`/health`, `/chat`, `/components/{component_id}`, `/audit-logs`).

## Prerequisites & Setup
1. Python 3.10+ (tested on Google Colab and BITS Prayogshala).
2. Copy `.env.example` to `.env` (no real secrets or PII).
3. Install dependencies: `pip install -r requirements.txt`

## Run Commands
Start the API server: `uvicorn src.api:app --reload`
Health check: `curl -s http://127.0.0.1:8000/health`

## Expected Input / Output
- **Blocked completion**: Requesting completion for `COMP-BOGIE-01` (`structural_repair`) returns `[Action Status: FAILED]` and lists missing historical records and unpassed/missing inspection checks without marking the stage complete.
- **Valid completion**: Requesting completion for `COMP-BRAKE-02` (`bench_testing`) returns `[Action Status: SUCCESS]` when required records and passed checks are present.
- **Multi-turn context**: Mentioning `COMP-BOGIE-01` in one turn carries context into follow-up turns without repeating the component ID.

## Tests, Evidence & Limitations
- Run tests: `pytest -v` (`7/7` passing).
- Execution screenshots from Prayogshala are saved under `evidence/prayogshala_screenshots/`.
- **Limitations**: Uses synthetic rolling-stock data only; rule-based intent routing in Phase I. Archival RAG, component genealogy, restoration progress analytics, and formal approval workflows are planned for Phase II.

## Team Ownership & Submission Artifacts
- Ownership details: `CONTRIBUTIONS.md` and `report/Group_69_A1_PhaseI_Report.pdf`.
- Walkthrough recording link (12–20 minutes): `STREAM_LINK.txt`.
