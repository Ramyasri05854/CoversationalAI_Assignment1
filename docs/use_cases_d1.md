# Deliverable D1 — Problem Definition & Five Use Cases (Group 69)

- Project Title: Railway Heritage Rolling-Stock Restoration Coordinator
- Domain: Heritage railway rolling-stock conservation and restoration workflow coordination
- Target Users: Restoration engineers, rolling-stock inspectors, workshop supervisors, and heritage archive coordinators
- Problem Statement: Restoration work on heritage rolling stock spans multiple physical stages, archival records, and inspection checks; marking a stage complete prematurely when mandatory historical documentation or inspection checks are missing risks unsafe operation or loss of historical authenticity.
- Boundaries & Safety: Phase I uses synthetic rolling-stock data only (no real PII, real credentials, or unapproved external actions) and enforces deterministic completion checks in SQLite. Phase II adds archival-document RAG, component genealogy, restoration progress analytics, and formal approval workflows.

## Five Core Use Cases

| ID | Scenario | Example User Input | Expected Behavior & Output | Success Criteria |
| :--- | :--- | :--- | :--- | :--- |
| UC-01 | Component Status & Record Check | Check status for COMP-BOGIE-01 | Retrieves component metadata, stage statuses, historical records, and inspection findings with SUCCESS state. | Accurate component summary returned from SQLite without errors. |
| UC-02 | Blocked Stage Completion | Mark structural_repair complete for COMP-BOGIE-01 | Blocks stage completion because drawing_spec and rivet_torque_check are missing; sets stage to blocked and returns FAILED. | Stage remains uncompleted; exact missing record/check names reported. |
| UC-03 | Valid Stage Completion | Complete bench_testing for COMP-BRAKE-02 | Verifies all required records and passed checks exist, marks stage completed, and returns SUCCESS. | Stage status updates to completed with timestamp and audit log entry. |
| UC-04 | Multi-Turn Context Retention | Turn 1: Check status for COMP-BOGIE-01; Turn 2: What inspection checks and records are logged? | Retains COMP-BOGIE-01 in session state so Turn 2 answers without repeating the component ID. | Turn 2 resolves COMP-BOGIE-01 automatically and lists its records/checks. |
| UC-05 | Ambiguous Input Clarification | Can we mark it complete now? | Detects missing component ID and asks a clarifying question with PENDING_APPROVAL status rather than guessing. | Prompts user for a valid component ID without crashing or fabricating success. |
