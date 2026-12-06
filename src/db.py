import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("evidence/group69_restoration.db")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    conn = get_connection(db_path)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS components (
        component_id TEXT PRIMARY KEY,
        asset_code TEXT NOT NULL,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        current_stage TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS restoration_stages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        component_id TEXT NOT NULL,
        stage_name TEXT NOT NULL,
        required_records_json TEXT NOT NULL,
        required_checks_json TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'in_progress',
        completed_at TEXT,
        UNIQUE(component_id, stage_name),
        FOREIGN KEY (component_id) REFERENCES components(component_id)
    );

    CREATE TABLE IF NOT EXISTS historical_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        component_id TEXT NOT NULL,
        record_type TEXT NOT NULL,
        source_ref TEXT NOT NULL,
        summary TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        FOREIGN KEY (component_id) REFERENCES components(component_id)
    );

    CREATE TABLE IF NOT EXISTS inspection_findings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        component_id TEXT NOT NULL,
        stage_name TEXT NOT NULL,
        check_name TEXT NOT NULL,
        inspector TEXT NOT NULL,
        status TEXT NOT NULL,
        notes TEXT NOT NULL,
        checked_at TEXT NOT NULL,
        FOREIGN KEY (component_id) REFERENCES components(component_id)
    );

    CREATE TABLE IF NOT EXISTS action_audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        action_name TEXT NOT NULL,
        execution_state TEXT NOT NULL,
        detail TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS dialogue_sessions (
        session_id TEXT PRIMARY KEY,
        active_component_id TEXT,
        active_stage TEXT,
        pending_action TEXT,
        updated_at TEXT NOT NULL
    );
    """)

    existing = cur.execute("SELECT COUNT(*) AS cnt FROM components").fetchone()["cnt"]
    if existing == 0:
        now = utc_now()
        components = [
            ("COMP-BOGIE-01", "LOCO-1904-NG", "Arch-Bar Bogie Frame Assembly", "bogie", "structural_repair", now),
            ("COMP-BRAKE-02", "COACH-1922-SL", "Westinghouse Triple Valve Unit", "braking", "bench_testing", now),
            ("COMP-PANEL-03", "COACH-1922-SL", "Teak Interior Bulkhead Panel", "bodywork", "surface_prep", now),
        ]
        cur.executemany(
            """INSERT INTO components (component_id, asset_code, name, category, current_stage, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            components,
        )

        stages = [
            (
                "COMP-BOGIE-01",
                "structural_repair",
                json.dumps(["archive_log", "drawing_spec"]),
                json.dumps(["crack_inspection", "rivet_torque_check"]),
                "in_progress",
                None,
            ),
            (
                "COMP-BRAKE-02",
                "bench_testing",
                json.dumps(["maintenance_ledger"]),
                json.dumps(["pressure_leak_test"]),
                "in_progress",
                None,
            ),
            (
                "COMP-PANEL-03",
                "surface_prep",
                json.dumps(["livery_record"]),
                json.dumps(["moisture_reading", "paint_strip_check"]),
                "in_progress",
                None,
            ),
        ]
        cur.executemany(
            """INSERT INTO restoration_stages
               (component_id, stage_name, required_records_json, required_checks_json, status, completed_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            stages,
        )

        hist_records = [
            ("COMP-BOGIE-01", "archive_log", "ARCH-1904-B12", "Original 1904 workshop repair entry noting axle-box re-bushing.", now),
            ("COMP-BRAKE-02", "maintenance_ledger", "LED-1922-V04", "1922 braking overhaul log confirming brass slide-valve replacement.", now),
            ("COMP-PANEL-03", "livery_record", "LIV-1922-T09", "Original varnish and teak grain specification sheet.", now),
        ]
        cur.executemany(
            """INSERT INTO historical_records (component_id, record_type, source_ref, summary, recorded_at)
               VALUES (?, ?, ?, ?, ?)""",
            hist_records,
        )

        findings = [
            ("COMP-BOGIE-01", "structural_repair", "crack_inspection", "Inspector_A", "PASSED", "No hairline fractures on main frame.", now),
            ("COMP-BRAKE-02", "bench_testing", "pressure_leak_test", "Inspector_B", "PASSED", "Held target test pressure for 15 mins.", now),
            ("COMP-PANEL-03", "surface_prep", "moisture_reading", "Inspector_C", "FAILED", "Timber moisture at 19% (above 14% threshold).", now),
        ]
        cur.executemany(
            """INSERT INTO inspection_findings
               (component_id, stage_name, check_name, inspector, status, notes, checked_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            findings,
        )

    conn.commit()
    conn.close()


def log_action(
    session_id: str,
    action_name: str,
    execution_state: str,
    detail: str,
    db_path: Path = DB_PATH,
) -> None:
    conn = get_connection(db_path)
    conn.execute(
        """INSERT INTO action_audit_log (session_id, action_name, execution_state, detail, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (session_id, action_name, execution_state, detail, utc_now()),
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Seeded SQLite database at:", DB_PATH)
