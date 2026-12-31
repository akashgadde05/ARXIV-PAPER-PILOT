"""
Simple in-memory store for history (no DB required to run locally).
Swap with Supabase/Postgres calls if needed.
"""
from datetime import datetime
import uuid

_history: list[dict] = []

def add_history(user_id: str, type_: str, topic: str, summary: str):
    _history.append({
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "type": type_,
        "topic": topic,
        "summary": summary,
        "created_at": datetime.utcnow().isoformat(),
    })

def get_history(user_id: str) -> list[dict]:
    return [h for h in _history if h["user_id"] == user_id]
