import os
from supabase import create_client, Client

_client: Client | None = None

def get_supabase() -> Client:
    global _client
    if _client is None:
        url = os.getenv("SUPABASE_URL", "")
        key = os.getenv("SUPABASE_SERVICE_KEY", "")
        if url and key:
            _client = create_client(url, key)
    return _client

async def save_history(user_id: str, type_: str, topic: str, summary: str):
    try:
        sb = get_supabase()
        if sb:
            sb.table("history").insert({
                "user_id": user_id,
                "type": type_,
                "topic": topic,
                "summary": summary,
            }).execute()
    except Exception:
        pass  # non-critical, don't break the request
