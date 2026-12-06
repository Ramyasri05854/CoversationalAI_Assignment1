from pathlib import Path
from fastapi.testclient import TestClient
from src.api import app
from src.db import init_db
from src.dialogue_manager import handle_turn
from src.restoration_service import add_historical_record, record_inspection_finding


def _fresh_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "group69_test.db"
    init_db(db_file)
    return db_file


def test_blocked_stage_completion_when_prerequisites_missing(tmp_path: Path) -> None:
    db_file = _fresh_db(tmp_path)
    out = handle_turn("s-block", "Mark structural_repair complete for COMP-BOGIE-01", db_path=db_file)
    assert out["action_state"] == "FAILED"
    assert out["data"]["completed"] is False
    assert "drawing_spec" in out["data"]["missing_records"]
    assert "rivet_torque_check" in out["data"]["missing_or_failed_checks"]


def test_valid_stage_completion_after_prerequisites_met(tmp_path: Path) -> None:
    db_file = _fresh_db(tmp_path)
    out = handle_turn("s-ok", "Complete bench_testing for COMP-BRAKE-02", db_path=db_file)
    assert out["action_state"] == "SUCCESS"
    assert out["data"]["completed"] is True


def test_multi_turn_context_without_repeating_component_id(tmp_path: Path) -> None:
    db_file = _fresh_db(tmp_path)
    turn1 = handle_turn("s-ctx", "Check status for COMP-BOGIE-01", db_path=db_file)
    assert turn1["context"]["active_component_id"] == "COMP-BOGIE-01"

    turn2 = handle_turn("s-ctx", "What inspection checks and records are logged?", db_path=db_file)
    assert turn2["action_state"] == "SUCCESS"
    assert "COMP-BOGIE-01" in turn2["reply"]
    assert "crack_inspection:PASSED" in turn2["reply"]


def test_ambiguous_input_asks_clarification(tmp_path: Path) -> None:
    db_file = _fresh_db(tmp_path)
    out = handle_turn("s-amb", "Can we mark it complete now?", db_path=db_file)
    assert out["action_state"] == "PENDING_APPROVAL"
    assert "component id" in out["reply"].lower()


def test_unknown_component_and_simulated_action_states(tmp_path: Path) -> None:
    db_file = _fresh_db(tmp_path)
    bad = handle_turn("s-edge", "Check status for COMP-FAKE-99", db_path=db_file)
    assert bad["action_state"] == "FAILED"

    sim = handle_turn("s-sim", "Do an archive search for bogie rivets", db_path=db_file)
    assert sim["action_state"] == "SIMULATED"


def test_logging_missing_record_and_check_enables_completion(tmp_path: Path) -> None:
    db_file = _fresh_db(tmp_path)
    add_historical_record(
        "s-fix",
        "COMP-BOGIE-01",
        "drawing_spec",
        "DRW-1904-B02",
        "Verified bogie frame dimensional blueprint.",
        db_path=db_file,
    )
    record_inspection_finding(
        "s-fix",
        "COMP-BOGIE-01",
        "structural_repair",
        "rivet_torque_check",
        "Inspector_A",
        "PASSED",
        "All frame rivets verified to specification.",
        db_path=db_file,
    )
    out = handle_turn("s-fix", "Complete structural_repair for COMP-BOGIE-01", db_path=db_file)
    assert out["action_state"] == "SUCCESS"
    assert out["data"]["completed"] is True


def test_fastapi_health_and_chat_endpoints(tmp_path: Path, monkeypatch) -> None:
    db_file = _fresh_db(tmp_path)
    monkeypatch.setattr("src.api.DB_PATH", db_file)
    client = TestClient(app)

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["group"] == 69

    chat_resp = client.post("/chat", json={"session_id": "api-s1", "message": "Check COMP-BRAKE-02"})
    assert chat_resp.status_code == 200
    assert chat_resp.json()["action_state"] == "SUCCESS"
