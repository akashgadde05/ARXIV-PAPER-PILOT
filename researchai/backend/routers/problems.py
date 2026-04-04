from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import List
from db import save_history

router = APIRouter()

class ProblemRequest(BaseModel):
    gaps: List[str]
    topic: str

@router.post("/generate")
async def generate_problems(req: ProblemRequest, request: Request):
    problems = []
    for gap in req.gaps[:5]:
        problems.append(
            f"This study investigates {gap.lower().replace('limited research on', '').strip()} "
            f"within the domain of {req.topic}. Despite recent advances, a significant gap remains "
            f"in understanding how {gap.lower().replace('limited research on', '').strip()} "
            f"can be effectively addressed. This research proposes a novel approach to bridge this gap "
            f"through systematic analysis and empirical evaluation."
        )

    user_id = request.headers.get("X-User-Id")
    if user_id:
        await save_history(user_id, "problem", req.topic, f"Generated {len(problems)} problem statements")

    return {"problems": problems}
