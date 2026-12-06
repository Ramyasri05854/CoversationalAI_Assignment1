from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from src.db import DB_PATH, get_connection, init_db
from src.dialogue_manager import handle_turn
from src.restoration_service import get_component_summary

app = FastAPI(
    title="Group 69 - Railway Heritage Rolling-Stock Restoration Coordinator",
    version="0.1.0-phase1",
)


class ChatRequest(BaseModel):
    session_id: str = "sess-default"
    message: str


@app.on_event("startup")
def on_startup() -> None:
    init_db(DB_PATH)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "group": 69, "phase": "Phase I"}


@app.post("/chat")
def chat(req: ChatRequest) -> dict:
    return handle_turn(session_id=req.session_id, user_message=req.message, db_path=DB_PATH)


@app.get("/components/{component_id}")
def component_detail(component_id: str) -> dict:
    data = get_component_summary(component_id.upper(), DB_PATH)
    if not data["found"]:
        raise HTTPException(status_code=404, detail="Component not found")
    return data


@app.get("/audit-logs")
def audit_logs(limit: int = 20) -> list:
    conn = get_connection(DB_PATH)
    rows = conn.execute(
        "SELECT * FROM action_audit_log ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
