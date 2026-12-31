import pytest
import asyncio
from services.literature.aggregator import are_similar_titles
from services.rag.chunker import DocumentChunker
from services.rag.hybrid_retriever import HybridRetriever
from services.rag.evidence_extractor import EvidenceExtractionAgent
from services.llm import MockProvider

def test_title_similarity_deduplication():
    t1 = "Attention Is All You Need"
    t2 = "Attention is all you need."
    t3 = "Attention Is All You Need: A Deep Dive"
    t4 = "Convolutional Networks for Vision"

    assert are_similar_titles(t1, t2) is True
    assert are_similar_titles(t1, t4) is False

def test_document_chunker_section_preservation():
    chunker = DocumentChunker(chunk_size_words=20, overlap_words=5)
    sample_pages = [
        {
            "page_number": 1,
            "active_section": "Abstract",
            "text": "Retrieval augmented generation enhances large language models by retrieving relevant factual documents from a corpus."
        },
        {
            "page_number": 2,
            "active_section": "Methodology",
            "text": "We implement a verification agent that cross-checks retrieved document sentences against generated claims using natural language inference."
        }
    ]
    chunks = chunker.chunk_paper(paper_id="paper_101", pages=sample_pages)
    assert len(chunks) >= 2
    assert chunks[0]["paper_id"] == "paper_101"
    assert chunks[0]["section"] == "Abstract"
    assert "Retrieval" in chunks[0]["chunk_text"]
    assert chunks[-1]["section"] == "Methodology"

def test_hybrid_retriever_bm25_and_dense():
    retriever = HybridRetriever()
    sample_chunks = [
        {
            "chunk_id": "c1",
            "paper_id": "p1",
            "page_number": 1,
            "section": "Methodology",
            "chunk_text": "We employ transformer self-attention mechanisms with positional encodings."
        },
        {
            "chunk_id": "c2",
            "paper_id": "p2",
            "page_number": 2,
            "section": "Evaluation",
            "chunk_text": "Medical diagnosis hallucinations were evaluated on PubMedQA benchmark achieving 94% accuracy."
        },
        {
            "chunk_id": "c3",
            "paper_id": "p3",
            "page_number": 3,
            "section": "Introduction",
            "chunk_text": "Reinforcement learning from human feedback aligns language models with user intent."
        }
    ]
    retriever.index_chunks(sample_chunks)
    
    results = retriever.retrieve("PubMedQA medical hallucinations accuracy", top_k=2)
    assert len(results) > 0
    top_result = results[0]
    assert top_result["chunk"]["chunk_id"] == "c2"
    assert top_result["score"] > 0.0

def test_evidence_extraction_mock_agent():
    mock_json = """{
        "items": [
            {
                "paper_id": "p2",
                "chunk_id": "c2",
                "claim": "Method achieves 94% accuracy on PubMedQA benchmark.",
                "evidence_text": "Medical diagnosis hallucinations were evaluated on PubMedQA benchmark achieving 94% accuracy.",
                "evidence_type": "SUPPORTED",
                "confidence": 0.95,
                "citation": "Medical RAG Paper, p. 2",
                "page_number": 2
            }
        ]
    }"""
    provider = MockProvider(canned_response=mock_json)
    agent = EvidenceExtractionAgent(provider)
    
    chunks = [{
        "chunk_id": "c2",
        "page_number": 2,
        "section": "Evaluation",
        "chunk_text": "Medical diagnosis hallucinations were evaluated on PubMedQA benchmark achieving 94% accuracy."
    }]
    
    items = asyncio.run(agent.extract_from_chunks(
        paper_id="p2",
        paper_title="Medical RAG Paper",
        chunks=chunks,
        research_question="Can verification reduce medical hallucinations?"
    ))
    assert len(items) == 1
    assert items[0].confidence == 0.95
    assert items[0].evidence_type.value == "SUPPORTED"

def test_knowledge_graph_endpoint(client):
    create_payload = {
        "title": "Agentic Verification Study",
        "research_question": "Does verification reduce hallucinations?",
        "domain": "AI"
    }
    p_res = client.post("/projects/", json=create_payload, headers={"X-User-Id": "test-user"})
    proj_id = p_res.json()["id"]

    import_payload = {
        "project_id": proj_id,
        "papers": [
            {
                "id": "2312.0001",
                "title": "Verifiable Neural Retrieval",
                "authors": ["Alice Smith", "Bob Jones"],
                "abstract": "We introduce verifiable retrieval with citation verification.",
                "year": "2024",
                "url": "https://arxiv.org/abs/2312.0001",
                "source": "arxiv",
                "citation_count": 12
            }
        ]
    }
    client.post("/literature/import", json=import_payload)

    graph_res = client.get(f"/literature/graph/{proj_id}")
    assert graph_res.status_code == 200
    graph_data = graph_res.json()
    assert "nodes" in graph_data
    assert "edges" in graph_data
    assert len(graph_data["nodes"]) >= 2
    assert len(graph_data["edges"]) >= 1
