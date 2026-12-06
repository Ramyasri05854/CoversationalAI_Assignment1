import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from src.db import DB_PATH, get_connection, log_action, utc_now

VALID_EXECUTION_STATES = {"SUCCESS", "SIMULATED", "FAILED", "PENDING_APPROVAL"}


def get_component_summary(component_id: str, db_path: Path = DB_PATH) -> Dict[str, Any]:
    conn = get_connection(db_path)
    comp = conn.execute(
        "SELECT * FROM components WHERE component_id = ?", (component_id,)
    ).fetchone()
    if not comp:
        conn.close()
        return {"found": False, "component_id": component_id}

    stages = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM restoration_stages WHERE component_id = ? ORDER BY id",
            (component_id,),
        ).fetchall()
    ]
    records = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM historical_records WHERE component_id = ? ORDER BY id",
            (component_id,),
        ).fetchall()
    ]
    findings = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM inspection_findings WHERE component_id = ? ORDER BY id",
            (component_id,),
        ).fetchall()
    ]
    conn.close()

    for s in stages:
        s["required_records"] = json.loads(s["required_records_json"])
        s["required_checks"] = json.loads(s["required_checks_json"])

    return {
        "found": True,
        "component": dict(comp),
        "stages": stages,
        "historical_records": records,
        "inspection_findings": findings,
    }


def add_historical_record(
    session_id: str,
    component_id: str,
    record_type: str,
    source_ref: str,
    summary: str,
    db_path: Path = DB_PATH,
) -> Dict[str, Any]:
    conn = get_connection(db_path)
    comp = conn.execute(
        "SELECT component_id FROM components WHERE component_id = ?", (component_id,)
    ).fetchone()
    if not comp:
        conn.close()
        detail = f"Cannot log historical record: unknown component '{component_id}'."
        log_action(session_id, "add_historical_record", "FAILED", detail, db_path)
        return {"ok": False, "execution_state": "FAILED", "message": detail}

    conn.execute(
        """INSERT INTO historical_records (component_id, record_type, source_ref, summary, recorded_at)
           VALUES (?, ?, ?, ?, ?)""",
        (component_id, record_type.strip(), source_ref.strip(), summary.strip(), utc_now()),
    )
    conn.commit()
    conn.close()

    detail = f"Added {record_type} ({source_ref}) to {component_id}."
    log_action(session_id, "add_historical_record", "SUCCESS", detail, db_path)
    return {"ok": True, "execution_state": "SUCCESS", "message": detail}


def record_inspection_finding(
    session_id: str,
    component_id: str,
    stage_name: str,
    check_name: str,
    inspector: str,
    status: str,
    notes: str,
    db_path: Path = DB_PATH,
) -> Dict[str, Any]:
    norm_status = status.strip().upper()
    if norm_status not in {"PASSED", "FAILED"}:
        detail = f"Invalid inspection status '{status}'. Expected PASSED or FAILED."
        log_action(session_id, "record_inspection_finding", "FAILED", detail, db_path)
        return {"ok": False, "execution_state": "FAILED", "message": detail}

    conn = get_connection(db_path)
    stage_row = conn.execute(
        "SELECT * FROM restoration_stages WHERE component_id = ? AND stage_name = ?",
        (component_id, stage_name),
    ).fetchone()
    if not stage_row:
        conn.close()
        detail = f"Stage '{stage_name}' not found for component '{component_id}'."
        log_action(session_id, "record_inspection_finding", "FAILED", detail, db_path)
        return {"ok": False, "execution_state": "FAILED", "message": detail}

    conn.execute(
        """INSERT INTO inspection_findings
           (component_id, stage_name, check_name, inspector, status, notes, checked_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (component_id, stage_name, check_name.strip(), inspector.strip(), norm_status, notes.strip(), utc_now()),
    )
    conn.commit()
    conn.close()

    detail = f"Recorded {check_name} = {norm_status} for {component_id} stage '{stage_name}'."
    log_action(session_id, "record_inspection_finding", "SUCCESS", detail, db_path)
    return {"ok": True, "execution_state": "SUCCESS", "message": detail}


def attempt_complete_stage(
    session_id: str,
    component_id: str,
    stage_name: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> Dict[str, Any]:
    conn = get_connection(db_path)
    comp = conn.execute(
        "SELECT * FROM components WHERE component_id = ?", (component_id,)
    ).fetchone()
    if not comp:
        conn.close()
        detail = f"Stage completion failed: component '{component_id}' does not exist."
        log_action(session_id, "attempt_complete_stage", "FAILED", detail, db_path)
        return {
            "completed": False,
            "execution_state": "FAILED",
            "missing_records": [],
            "missing_or_failed_checks": [],
            "message": detail,
        }

    target_stage = stage_name or comp["current_stage"]
    stage_row = conn.execute(
        "SELECT * FROM restoration_stages WHERE component_id = ? AND stage_name = ?",
        (component_id, target_stage),
    ).fetchone()
    if not stage_row:
        conn.close()
        detail = f"Stage completion failed: stage '{target_stage}' not defined for '{component_id}'."
        log_action(session_id, "attempt_complete_stage", "FAILED", detail, db_path)
        return {
            "completed": False,
            "execution_state": "FAILED",
            "missing_records": [],
            "missing_or_failed_checks": [],
            "message": detail,
        }

    required_records: List[str] = json.loads(stage_row["required_records_json"])
    required_checks: List[str] = json.loads(stage_row["required_checks_json"])

    present_records = {
        r["record_type"]
        for r in conn.execute(
            "SELECT DISTINCT record_type FROM historical_records WHERE component_id = ?",
            (component_id,),
        ).fetchall()
    }

    passed_checks = {
        r["check_name"]
        for r in conn.execute(
            """SELECT DISTINCT check_name FROM inspection_findings
               WHERE component_id = ? AND stage_name = ? AND status = 'PASSED'""",
            (component_id, target_stage),
        ).fetchall()
    }

    missing_records = [rec for rec in required_records if rec not in present_records]
    missing_or_failed_checks = [chk for chk in required_checks if chk not in passed_checks]

    if missing_records or missing_or_failed_checks:
        conn.execute(
            "UPDATE restoration_stages SET status = 'blocked' WHERE component_id = ? AND stage_name = ?",
            (component_id, target_stage),
        )
        conn.commit()
        conn.close()

        reasons = []
        if missing_records:
            reasons.append(f"missing historical records: {', '.join(missing_records)}")
        if missing_or_failed_checks:
            reasons.append(f"unpassed/missing inspection checks: {', '.join(missing_or_failed_checks)}")
        msg = (
            f"BLOCKED: Cannot mark stage '{target_stage}' complete for {component_id} "
            f"due to {'; '.join(reasons)}."
        )
        log_action(session_id, "attempt_complete_stage", "FAILED", msg, db_path)
        return {
            "completed": False,
            "execution_state": "FAILED",
            "stage_name": target_stage,
            "missing_records": missing_records,
            "missing_or_failed_checks": missing_or_failed_checks,
            "message": msg,
        }

    completed_ts = utc_now()
    conn.execute(
        """UPDATE restoration_stages
           SET status = 'completed', completed_at = ?
           WHERE component_id = ? AND stage_name = ?""",
        (completed_ts, component_id, target_stage),
    )
    conn.execute(
        "UPDATE components SET updated_at = ? WHERE component_id = ?",
        (completed_ts, component_id),
    )
    conn.commit()
    conn.close()

    msg = f"Stage '{target_stage}' is now COMPLETED for {component_id} (all required records and checks verified)."
    log_action(session_id, "attempt_complete_stage", "SUCCESS", msg, db_path)
    return {
        "completed": True,
        "execution_state": "SUCCESS",
        "stage_name": target_stage,
        "missing_records": [],
        "missing_or_failed_checks": [],
        "message": msg,
    }


def simulate_archive_lookup(session_id: str, query_term: str, db_path: Path = DB_PATH) -> Dict[str, Any]:
    detail = f"[SIMULATED Phase I stub] Queried archival index for '{query_term}'; full archival RAG is scheduled for Phase II."
    log_action(session_id, "simulate_archive_lookup", "SIMULATED", detail, db_path)
    return {
        "execution_state": "SIMULATED",
        "message": detail,
    }
