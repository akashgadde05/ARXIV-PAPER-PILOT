from fastapi import APIRouter, Request
from pydantic import BaseModel
from db import save_history

router = APIRouter()

class CitationRequest(BaseModel):
    paper: dict
    style: str

def format_citation(p: dict, style: str) -> str:
    title   = p.get("title", "Unknown Title")
    authors = p.get("authors", "Unknown Author")
    year    = p.get("year", "n.d.")
    journal = p.get("journal", "Unknown Journal")
    doi     = p.get("doi", "")
    doi_str = f" https://doi.org/{doi}" if doi else ""

    if style == "APA":
        return f"{authors} ({year}). {title}. {journal}.{doi_str}"
    elif style == "IEEE":
        return f'{authors}, "{title}," {journal}, {year}.{doi_str}'
    elif style == "MLA":
        return f'{authors}. "{title}." {journal}, {year}.{doi_str}'
    elif style == "BibTeX":
        key = authors.split()[0].lower() + year
        return (f"@article{{{key},\n"
                f"  author  = {{{authors}}},\n"
                f"  title   = {{{title}}},\n"
                f"  journal = {{{journal}}},\n"
                f"  year    = {{{year}}},\n"
                f"  doi     = {{{doi}}}\n}}")
    return f"{authors} ({year}). {title}. {journal}."

@router.post("/cite")
async def generate_citation(req: CitationRequest, request: Request):
    citation = format_citation(req.paper, req.style)

    user_id = request.headers.get("X-User-Id")
    if user_id:
        await save_history(user_id, "citation", req.paper.get("title", "")[:50], f"{req.style} citation generated")

    return {"citation": citation}
