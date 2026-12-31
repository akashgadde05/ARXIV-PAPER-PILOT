from fastapi import APIRouter, Header
from pydantic import BaseModel

router = APIRouter()

class CitationRequest(BaseModel):
    paper: dict
    style: str

def format_citation(paper: dict, style: str) -> str:
    title   = paper.get("title", "Untitled")
    authors = paper.get("authors", "Unknown Author")
    year    = paper.get("year", "n.d.")
    journal = paper.get("journal", "Unknown Journal")
    doi     = paper.get("doi", "")
    doi_str = f" https://doi.org/{doi}" if doi else ""

    style = style.upper()
    if style == "APA":
        return f"{authors} ({year}). {title}. {journal}.{doi_str}"
    elif style == "IEEE":
        return f'{authors}, "{title}," {journal}, {year}.{doi_str}'
    elif style == "MLA":
        return f'{authors}. "{title}." {journal}, {year}.{doi_str}'
    elif style == "BIBTEX":
        key = authors.split()[0].lower() + year
        return (
            f"@article{{{key},\n"
            f"  author  = {{{authors}}},\n"
            f"  title   = {{{title}}},\n"
            f"  journal = {{{journal}}},\n"
            f"  year    = {{{year}}},\n"
            f"  doi     = {{{doi}}}\n"
            f"}}"
        )
    return f"{authors} ({year}). {title}. {journal}.{doi_str}"

@router.post("/cite")
async def generate_citation(req: CitationRequest, x_user_id: str = Header(default="anonymous")):
    citation = format_citation(req.paper, req.style)
    return {"citation": citation}
