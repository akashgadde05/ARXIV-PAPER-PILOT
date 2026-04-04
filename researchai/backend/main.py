from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from routers import papers, gaps, problems, tutor, draft, publish, history

app = FastAPI(title="ResearchAI API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://*.vercel.app"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(papers.router,   prefix="/papers")
app.include_router(gaps.router,     prefix="/gaps")
app.include_router(problems.router, prefix="/problems")
app.include_router(tutor.router,    prefix="/tutor")
app.include_router(draft.router,    prefix="/draft")
app.include_router(publish.router,  prefix="/publish")
app.include_router(history.router,  prefix="/history")

@app.get("/health")
def health():
    return {"status": "ok"}
