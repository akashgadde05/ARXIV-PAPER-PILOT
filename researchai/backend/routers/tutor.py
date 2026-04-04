from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import List
import httpx, os
from db import save_history

router = APIRouter()

HF_API = "https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2"

class ChatRequest(BaseModel):
    message: str
    history: List[dict] = []

@router.post("/chat")
async def chat(req: ChatRequest, request: Request):
    # Build prompt
    system = "You are a helpful academic research tutor for university students. Give clear, concise, accurate answers about research methodology, paper writing, and academic topics."
    
    history_text = ""
    for msg in req.history[-6:]:  # last 6 messages for context
        role = "User" if msg["role"] == "user" else "Assistant"
        history_text += f"{role}: {msg['content']}\n"

    prompt = f"<s>[INST] {system}\n\n{history_text}User: {req.message} [/INST]"

    hf_token = os.getenv("HF_TOKEN", "")
    headers = {"Authorization": f"Bearer {hf_token}"} if hf_token else {}

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(HF_API, json={
                "inputs": prompt,
                "parameters": {"max_new_tokens": 400, "temperature": 0.7, "return_full_text": False}
            }, headers=headers)
        
        result = r.json()
        if isinstance(result, list) and result:
            response = result[0].get("generated_text", "").strip()
        elif isinstance(result, dict) and "error" in result:
            response = f"Model loading ({result['error']}). Try again in 20 seconds."
        else:
            response = "I couldn't generate a response. Please try again."
    except Exception as e:
        response = f"Connection error: {str(e)}"

    user_id = request.headers.get("X-User-Id")
    if user_id:
        await save_history(user_id, "tutor", req.message[:50], "AI tutor session")

    return {"response": response}
