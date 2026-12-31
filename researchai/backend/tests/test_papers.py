import asyncio

import httpx
import pytest
from fastapi import HTTPException

from routers import papers


def test_search_papers_timeout_returns_gateway_timeout(monkeypatch):
    class TimeoutClient:
        def __init__(self, timeout):
            assert timeout.read == 45.0

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def get(self, url, params):
            raise httpx.ReadTimeout("upstream timed out")

    monkeypatch.setattr(papers.httpx, "AsyncClient", TimeoutClient)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(papers.search_papers(query="graph neural network", max=10))

    assert exc_info.value.status_code == 504
    assert exc_info.value.detail == "arXiv search timed out. Please try again."


def test_search_papers_parses_arxiv_results(monkeypatch):
    response = httpx.Response(
        200,
        request=httpx.Request("GET", "https://export.arxiv.org/api/query"),
        text="""<?xml version="1.0"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>https://arxiv.org/abs/2401.12345v1</id>
            <title>Graph Neural Networks</title>
            <summary>A paper abstract.</summary>
            <author><name>Test Author</name></author>
            <published>2024-01-15T00:00:00Z</published>
          </entry>
        </feed>""",
    )

    class SuccessfulClient:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def get(self, url, params):
            assert url == "https://export.arxiv.org/api/query"
            assert params["search_query"] == "all:graph neural network"
            return response

    monkeypatch.setattr(papers.httpx, "AsyncClient", SuccessfulClient)

    result = asyncio.run(papers.search_papers(query="graph neural network", max=10))

    assert result["papers"] == [
        {
            "id": "2401.12345v1",
            "title": "Graph Neural Networks",
            "abstract": "A paper abstract.",
            "authors": ["Test Author"],
            "year": "2024",
            "url": "https://arxiv.org/abs/2401.12345v1",
            "pdf_url": "https://arxiv.org/pdf/2401.12345v1.pdf",
            "source": "arxiv",
        }
    ]


def test_search_papers_falls_back_when_arxiv_is_rate_limited(monkeypatch):
    response = httpx.Response(
        429,
        request=httpx.Request("GET", "https://export.arxiv.org/api/query"),
        headers={"retry-after": "30"},
    )

    class RateLimitedClient:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def get(self, url, params):
            return response

    async def fallback(query, max_results):
        return [{
            "id": "cr_10.1000_example",
            "title": "Fallback Graph Research",
            "abstract": "A fallback abstract.",
            "authors": ["Fallback Author"],
            "year": "2024",
            "url": "https://doi.org/10.1000/example",
            "pdf_url": None,
            "source": "crossref",
        }][:max_results]

    monkeypatch.setattr(papers.httpx, "AsyncClient", RateLimitedClient)
    monkeypatch.setattr(papers, "_fallback_paper_search", fallback)

    result = asyncio.run(papers.search_papers(query="graph neural network", max=10))

    assert result["papers"][0]["title"] == "Fallback Graph Research"
