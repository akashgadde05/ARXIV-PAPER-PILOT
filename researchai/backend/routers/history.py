from fastapi import APIRouter, Header
from db import get_history

router = APIRouter()

@router.get("")
async def history(x_user_id: str = Header(default="anonymous")):
    return {"history": get_history(x_user_id)}
