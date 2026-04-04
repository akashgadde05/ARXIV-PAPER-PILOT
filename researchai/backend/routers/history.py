from fastapi import APIRouter, Request
from db import get_supabase

router = APIRouter()

@router.get("")
async def get_history(request: Request):
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        return {"history": []}

    sb = get_supabase()
    if not sb:
        return {"history": []}

    try:
        result = sb.table("history") \
            .select("*") \
            .eq("user_id", user_id) \
            .order("created_at", desc=True) \
            .limit(50) \
            .execute()
        return {"history": result.data or []}
    except Exception:
        return {"history": []}
