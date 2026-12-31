import uuid
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Header, UploadFile, File, Form
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db
from models.entities import Project, Paper, PaperChunk, Evidence
from schemas.research import PaperSchema, EvidenceSchema
from services.literature.aggregator import LiteratureAggregator
from services.rag.pdf_parser import PDFParser
from services.rag.chunker import DocumentChunker
from services.rag.hybrid_retriever import HybridRetriever
from services.rag.evidence_extractor import EvidenceExtractionAgent
from services.llm import get_llm_provider

router = APIRouter()
aggregator = LiteratureAggregator()
chunker = DocumentChunker()
project_retrievers: Dict[str, HybridRetriever] = {}

class SearchRequest(BaseModel):
    query: str
    max_results: int = 15
    min_year: Optional[int] = None

class ImportPapersRequest(BaseModel):
    project_id: str
    papers: List[PaperSchema]

class HybridQueryRequest(BaseModel):
    project_id: str
    query: str
    top_k: int = 5
    section_filter: Optional[str] = None

@router.post("/search")
async def multi_source_search(data: SearchRequest):
    """Searches arXiv, Semantic Scholar, and Crossref with deduplication and metadata enrichment."""
    papers = await aggregator.search_all(
        query=data.query,
        max_per_source=data.max_results,
        min_year=data.min_year
    )
    return {"papers": papers, "total_found": len(papers)}

@router.post("/import")
def import_papers_to_project(
    data: ImportPapersRequest,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == data.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    imported = []
    for p in data.papers:
        existing = db.query(Paper).filter(Paper.id == p.id, Paper.project_id == project.id).first()
        if not existing:
            paper_obj = Paper(
                id=p.id,
                project_id=project.id,
                title=p.title,
                authors=p.authors,
                abstract=p.abstract,
                year=p.year,
                doi=p.doi,
                url=p.url,
                venue=p.venue,
                citation_count=p.citation_count or 0,
                source=p.source,
                pdf_url=getattr(p, "pdf_url", None)
            )
            db.add(paper_obj)
            
            # Immediately generate synthetic chunk from abstract for instant retrieval
            chunk = PaperChunk(
                paper_id=p.id,
                page_number=1,
                section="Abstract",
                chunk_text=p.abstract
            )
            db.add(chunk)
            imported.append(p.id)

    db.commit()
    return {"message": f"Successfully imported {len(imported)} papers to project.", "paper_ids": imported}

@router.post("/upload-pdf")
async def upload_pdf(
    project_id: str = Form(...),
    paper_id: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Uploads and parses a PDF paper into section-aware chunks."""
    paper = db.query(Paper).filter(Paper.id == paper_id, Paper.project_id == project_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found in project")

    contents = await file.read()
    try:
        pages = PDFParser.extract_from_bytes(contents)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse PDF: {str(e)}")

    chunks = chunker.chunk_paper(paper_id=paper_id, pages=pages)
    
    # Store chunks in database
    for c in chunks:
        chunk_obj = PaperChunk(
            id=c["chunk_id"],
            paper_id=paper_id,
            page_number=c["page_number"],
            section=c["section"],
            chunk_text=c["chunk_text"],
            metadata_json=c["metadata"]
        )
        db.add(chunk_obj)
    db.commit()

    # Re-index project retriever
    all_chunks = db.query(PaperChunk).join(Paper).filter(Paper.project_id == project_id).all()
    chunk_dicts = [
        {"chunk_id": ch.id, "paper_id": ch.paper_id, "page_number": ch.page_number, "section": ch.section, "chunk_text": ch.chunk_text}
        for ch in all_chunks
    ]
    retriever = HybridRetriever()
    retriever.index_chunks(chunk_dicts)
    project_retrievers[project_id] = retriever

    return {"message": "PDF uploaded, parsed, and indexed", "total_chunks": len(chunks)}

@router.post("/retrieve")
def hybrid_retrieve(
    data: HybridQueryRequest,
    db: Session = Depends(get_db)
):
    """Executes hybrid BM25 + dense vector search across project paper chunks."""
    retriever = project_retrievers.get(data.project_id)
    if not retriever:
        all_chunks = db.query(PaperChunk).join(Paper).filter(Paper.project_id == data.project_id).all()
        if not all_chunks:
            return {"results": []}
        chunk_dicts = [
            {"chunk_id": ch.id, "paper_id": ch.paper_id, "page_number": ch.page_number, "section": ch.section, "chunk_text": ch.chunk_text}
            for ch in all_chunks
        ]
        retriever = HybridRetriever()
        retriever.index_chunks(chunk_dicts)
        project_retrievers[data.project_id] = retriever

    results = retriever.retrieve(
        query=data.query,
        top_k=data.top_k,
        section_filter=data.section_filter
    )
    return {"query": data.query, "results": results}

@router.post("/extract-evidence")
async def extract_project_evidence(
    project_id: str,
    db: Session = Depends(get_db)
):
    """Runs the Evidence Extraction Agent on all papers in the project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    llm = get_llm_provider()
    agent = EvidenceExtractionAgent(llm)
    
    extracted_total = []
    for paper in project.papers:
        chunks = [
            {"chunk_id": ch.id, "page_number": ch.page_number, "section": ch.section, "chunk_text": ch.chunk_text}
            for ch in paper.chunks
        ]
        if not chunks:
            chunks = [{"chunk_id": f"{paper.id}_abs", "page_number": 1, "section": "Abstract", "chunk_text": paper.abstract}]

        items = await agent.extract_from_chunks(
            paper_id=paper.id,
            paper_title=paper.title,
            chunks=chunks,
            research_question=project.research_question
        )

        for item in items:
            ev_obj = Evidence(
                project_id=project.id,
                paper_id=paper.id,
                chunk_id=item.chunk_id,
                claim=item.claim,
                evidence_text=item.evidence_text,
                evidence_type=item.evidence_type.value,
                confidence=item.confidence,
                citation=item.citation
            )
            db.add(ev_obj)
            extracted_total.append(item.model_dump())

    db.commit()
    return {"message": f"Extracted {len(extracted_total)} evidence items.", "evidence": extracted_total}

@router.get("/graph/{project_id}")
def get_research_graph(
    project_id: str,
    db: Session = Depends(get_db)
):
    """Builds Research Knowledge Graph nodes and edges for visualization."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    nodes = []
    edges = []

    # Project central node
    nodes.append({
        "id": f"proj_{project.id}",
        "label": project.title[:30] + "...",
        "type": "Project",
        "details": project.research_question
    })

    # Paper nodes & edges
    for p in project.papers:
        p_node_id = f"paper_{p.id}"
        nodes.append({
            "id": p_node_id,
            "label": p.title[:25] + "...",
            "type": "Paper",
            "year": p.year,
            "citations": p.citation_count
        })
        edges.append({
            "source": f"proj_{project.id}",
            "target": p_node_id,
            "relation": "INCLUDES"
        })

    # Evidence nodes & edges
    for ev in project.evidence:
        ev_node_id = f"ev_{ev.id}"
        nodes.append({
            "id": ev_node_id,
            "label": ev.claim[:25] + "...",
            "type": "Evidence",
            "confidence": ev.confidence,
            "evidence_type": ev.evidence_type
        })
        edges.append({
            "source": f"paper_{ev.paper_id}",
            "target": ev_node_id,
            "relation": "EVIDENCES"
        })

    # Gap nodes & edges
    for gap in project.gaps:
        gap_node_id = f"gap_{gap.id}"
        nodes.append({
            "id": gap_node_id,
            "label": gap.description[:25] + "...",
            "type": "Gap",
            "category": gap.category,
            "novelty": gap.novelty_score
        })
        edges.append({
            "source": f"proj_{project.id}",
            "target": gap_node_id,
            "relation": "IDENTIFIED_GAP"
        })

    # Hypothesis nodes & edges
    for hyp in project.hypotheses:
        hyp_node_id = f"hyp_{hyp.id}"
        nodes.append({
            "id": hyp_node_id,
            "label": hyp.statement[:25] + "...",
            "type": "Hypothesis",
            "status": hyp.status
        })
        edges.append({
            "source": f"proj_{project.id}",
            "target": hyp_node_id,
            "relation": "PROPOSES_HYPOTHESIS"
        })

    return {"nodes": nodes, "edges": edges}
