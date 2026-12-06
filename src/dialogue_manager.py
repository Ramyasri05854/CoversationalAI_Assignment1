import re
from pathlib import Path
from typing import Any, Dict, Optional
from src.db import DB_PATH, get_connection, log_action, utc_now
from src.restoration_service import (
    add_historical_record,
    attempt_complete_stage,
    get_component_summary,
    record_inspection_finding,
    simulate_archive_lookup,
)

COMPONENT_PATTERN = re.compile(r"\bCOMP-[A-Z0-9]+-\d+\b", re.IGNORECASE)
STAGE_KEYWORDS = {
    "structural": "structural_repair",
    "structural_repair": "structural_repair",
    "bench": "bench_testing",
    "bench_testing": "bench_testing",
    "brake": "bench_testing",
    "surface": "surface_prep",
    "surface_prep": "surface_prep",
    "panel": "surface_prep",
}


def _load_session(session_id: str, db_path: Path = DB_PATH) -> Dict[str, Any]:
    conn = get_connection(db_path)
    row = conn.execute(
        "SELECT * FROM dialogue_sessions WHERE session_id = ?", (session_id,)
    ).fetchone()
    if not row:
        now = utc_now()
        conn.execute(
            """INSERT INTO dialogue_sessions (session_id, active_component_id, active_stage, pending_action, updated_at)
               VALUES (?, NULL, NULL, NULL, ?)""",
            (session_id, now),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM dialogue_sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
    conn.close()
    return dict(row)


def _save_session(
    session_id: str,
    active_component_id: Optional[str],
    active_stage: Optional[str],
    pending_action: Optional[str],
    db_path: Path = DB_PATH,
) -> None:
    conn = get_connection(db_path)
    conn.execute(
        """UPDATE dialogue_sessions
           SET active_component_id = ?, active_stage = ?, pending_action = ?, updated_at = ?
           WHERE session_id = ?""",
        (active_component_id, active_stage, pending_action, utc_now(), session_id),
    )
    conn.commit()
    conn.close()


def _extract_stage(text_lower: str) -> Optional[str]:
    for kw, stage in STAGE_KEYWORDS.items():
        if kw in text_lower:
            return stage
    return None


def handle_turn(
    session_id: str,
    user_message: str,
    db_path: Path = DB_PATH,
) -> Dict[str, Any]:
    msg = (user_message or "").strip()
    if not msg:
        detail = "Empty input received; please enter a restoration query or command."
        log_action(session_id, "handle_turn", "FAILED", detail, db_path)
        return {
            "session_id": session_id,
            "action_state": "FAILED",
            "reply": detail,
            "context": _load_session(session_id, db_path),
        }

    sess = _load_session(session_id, db_path)
    active_comp = sess.get("active_component_id")
    active_stage = sess.get("active_stage")
    pending_action = sess.get("pending_action")

    comp_match = COMPONENT_PATTERN.search(msg)
    if comp_match:
        active_comp = comp_match.group(0).upper()

    detected_stage = _extract_stage(msg.lower())
    if detected_stage:
        active_stage = detected_stage

    lower = msg.lower()

    if pending_action == "awaiting_complete_target" and active_comp:
        res = attempt_complete_stage(session_id, active_comp, active_stage, db_path)
        _save_session(session_id, active_comp, active_stage, None, db_path)
        return {
            "session_id": session_id,
            "action_state": res["execution_state"],
            "reply": f"[Action Status: {res['execution_state']}] {res['message']}",
            "data": res,
            "context": _load_session(session_id, db_path),
        }

    if any(k in lower for k in ["complete", "mark done", "finish stage", "close stage"]):
        if not active_comp:
            _save_session(session_id, None, active_stage, "awaiting_complete_target", db_path)
            return {
                "session_id": session_id,
                "action_state": "PENDING_APPROVAL",
                "reply": (
                    "[Action Status: PENDING_APPROVAL / CLARIFICATION NEEDED] "
                    "Which rolling-stock component ID should I check for stage completion "
                    "(e.g., COMP-BOGIE-01, COMP-BRAKE-02, or COMP-PANEL-03)?"
                ),
                "context": _load_session(session_id, db_path),
            }
        res = attempt_complete_stage(session_id, active_comp, active_stage, db_path)
        _save_session(session_id, active_comp, active_stage, None, db_path)
        return {
            "session_id": session_id,
            "action_state": res["execution_state"],
            "reply": f"[Action Status: {res['execution_state']}] {res['message']}",
            "data": res,
            "context": _load_session(session_id, db_path),
        }

    if lower.startswith("add record"):
        if not active_comp:
            return {
                "session_id": session_id,
                "action_state": "FAILED",
                "reply": "[Action Status: FAILED] Please specify a component ID (e.g., COMP-BOGIE-01) before adding a record.",
                "context": _load_session(session_id, db_path),
            }
        parts = msg.split(maxsplit=5)
        if len(parts) < 5:
            return {
                "session_id": session_id,
                "action_state": "FAILED",
                "reply": "[Action Status: FAILED] Usage: add record <record_type> <source_ref> <summary>",
                "context": _load_session(session_id, db_path),
            }
        rec_type, src_ref = parts[2], parts[3]
        summary = parts[4] if len(parts) == 5 else parts[5]
        res = add_historical_record(session_id, active_comp, rec_type, src_ref, summary, db_path)
        _save_session(session_id, active_comp, active_stage, None, db_path)
        return {
            "session_id": session_id,
            "action_state": res["execution_state"],
            "reply": f"[Action Status: {res['execution_state']}] {res['message']}",
            "data": res,
            "context": _load_session(session_id, db_path),
        }

    if lower.startswith("log check"):
        if not active_comp:
            return {
                "session_id": session_id,
                "action_state": "FAILED",
                "reply": "[Action Status: FAILED] Please specify a component ID before logging an inspection check.",
                "context": _load_session(session_id, db_path),
            }
        parts = msg.split(maxsplit=5)
        if len(parts) < 5:
            return {
                "session_id": session_id,
                "action_state": "FAILED",
                "reply": "[Action Status: FAILED] Usage: log check <check_name> <PASSED|FAILED> <notes>",
                "context": _load_session(session_id, db_path),
            }
        chk_name, chk_status = parts[2], parts[3]
        notes = parts[4] if len(parts) == 5 else parts[5]
        stage_to_use = active_stage or get_component_summary(active_comp, db_path)["component"]["current_stage"]
        res = record_inspection_finding(
            session_id, active_comp, stage_to_use, chk_name, "Engineer_Lead", chk_status, notes, db_path
        )
        _save_session(session_id, active_comp, stage_to_use, None, db_path)
        return {
            "session_id": session_id,
            "action_state": res["execution_state"],
            "reply": f"[Action Status: {res['execution_state']}] {res['message']}",
            "data": res,
            "context": _load_session(session_id, db_path),
        }

    if "archive search" in lower or "rag" in lower:
        res = simulate_archive_lookup(session_id, msg, db_path)
        _save_session(session_id, active_comp, active_stage, None, db_path)
        return {
            "session_id": session_id,
            "action_state": res["execution_state"],
            "reply": f"[Action Status: {res['execution_state']}] {res['message']}",
            "data": res,
            "context": _load_session(session_id, db_path),
        }

    if active_comp:
        summary = get_component_summary(active_comp, db_path)
        if not summary["found"]:
            _save_session(session_id, None, active_stage, None, db_path)
            detail = f"Component '{active_comp}' was not found in the restoration registry."
            log_action(session_id, "get_component_summary", "FAILED", detail, db_path)
            return {
                "session_id": session_id,
                "action_state": "FAILED",
                "reply": f"[Action Status: FAILED] {detail}",
                "context": _load_session(session_id, db_path),
            }
        _save_session(session_id, active_comp, active_stage, None, db_path)
        log_action(session_id, "get_component_summary", "SUCCESS", f"Retrieved summary for {active_comp}.", db_path)
        comp = summary["component"]
        stages_txt = ", ".join(f"{s['stage_name']} ({s['status']})" for s in summary["stages"])
        checks_txt = ", ".join(f"{f['check_name']}:{f['status']}" for f in summary["inspection_findings"]) or "none"
        recs_txt = ", ".join(f"{r['record_type']}[{r['source_ref']}]" for r in summary["historical_records"]) or "none"
        return {
            "session_id": session_id,
            "action_state": "SUCCESS",
            "reply": (
                f"[Action Status: SUCCESS] {comp['component_id']} ({comp['name']}, Asset: {comp['asset_code']}) — "
                f"Stages: {stages_txt} | Records: {recs_txt} | Checks: {checks_txt}."
            ),
            "data": summary,
            "context": _load_session(session_id, db_path),
        }

    return {
        "session_id": session_id,
        "action_state": "PENDING_APPROVAL",
        "reply": (
            "[Action Status: PENDING_APPROVAL / CLARIFICATION NEEDED] "
            "Could you specify a component ID (like COMP-BOGIE-01 or COMP-BRAKE-02) and whether you want "
            "its status, to log a record/check, or to attempt completing a restoration stage?"
        ),
        "context": _load_session(session_id, db_path),
    }
