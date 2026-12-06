# Group 69 — Railway Heritage Rolling-Stock Restoration Coordinator (Phase I)

Conversational AI coordinator for **S1-26_AIMLCZG521 (Conversational AI)** built with **Python**, **FastAPI**, and **SQLite**.
It tracks rolling-stock restoration components, work stages, historical records, and inspection findings, and prevents a restoration stage from being marked complete when required records or passed inspection checks are missing.

## Architecture Overview
- `src/db.py`: SQLite schema initialization, synthetic seed records, dialogue session storage, and action audit logging.
- `src/restoration_service.py`: Deterministic stage-completion gatekeeper, record/check logging, and explicit action state reporting (`SUCCESS`, `SIMULATED`, `FAILED`, `PENDING_APPROVAL`).
- `src/dialogue_manager.py`: Multi-turn session slot tracking (`active_component_id`, `active_stage`, pending clarifications) and conversational intent routing.
- `src/api.py`: FastAPI REST interface (`/health`, `/chat`, `/components/{component_id}`, `/audit-logs`).

## Prerequisites & Setup
1. Python 3.10+ (tested in Google Colab; also to be verified on BITS Prayogshala).
2. Copy `.env.example` to `.env` (no real secrets or PII).
3. Install dependencies: `pip install -r requirements.txt`

## Run Commands
Start the FastAPI application: `uvicorn src.api:app --reload`
Health check: `curl [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)`

## Expected Input / Output
- **Blocked completion**: Requesting completion for `COMP-BOGIE-01` (`structural_repair`) returns `[Action Status: FAILED]` and lists missing historical records and unpassed/missing inspection checks without marking the stage complete.
- **Valid completion**: Requesting completion for `COMP-BRAKE-02` (`bench_testing`) returns `[Action Status: SUCCESS]` when required records and passed checks are present.
- **Multi-turn context**: Mentioning `COMP-BOGIE-01` in one turn allows follow-up questions in the next turn without repeating the ID.

## Tests & Known Limitations
Run automated tests: `pytest -v`
- **Limitations**: Uses synthetic heritage rolling-stock data only; rule-based intent routing in Phase I; archival RAG, component genealogy, restoration progress analytics, and formal approval workflows are deferred to Phase II.

## Team Ownership & Submission Artifacts
- Four-member ownership matrix: see `CONTRIBUTIONS.md` and `report/Group_69_A1_Phasel_Report.pdf`.
- Microsoft Stream walkthrough link (12-20 minutes): see `STREAM_LINK.txt`.
