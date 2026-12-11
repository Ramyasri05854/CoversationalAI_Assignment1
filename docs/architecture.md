# Deliverable D2 — Architecture & Data Flow (Group 69)

### High-Level Flow
1. Client / API (src/api.py): Receives POST /chat, GET /components/{component_id}, GET /audit-logs, or GET /health requests.
2. Dialogue Manager (src/dialogue_manager.py): Extracts component/stage mentions, loads/updates session slots in SQLite, handles clarification prompts, and routes intents.
3. Restoration Service & Gatekeeper (src/restoration_service.py): Validates historical records and passed inspection checks before allowing stage completion; tags actions with SUCCESS, SIMULATED, FAILED, or PENDING_APPROVAL.
4. SQLite Store (src/db.py): Persists components, restoration_stages, historical_records, inspection_findings, action_audit_log, and dialogue_sessions!
