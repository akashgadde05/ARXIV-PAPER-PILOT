from routers import tutor


def test_pipeline_rag_retrieves_relevant_paper_and_gap(monkeypatch):
    context = {
        "topic": "Graph Neural Networks",
        "selectedPapers": [
            {
                "id": "2401.1",
                "title": "Privacy-Preserving Graph Representation Learning",
                "authors": ["A. Author"],
                "abstract": "This paper studies privacy-preserving graph neural network aggregation.",
                "year": "2024",
                "url": "https://arxiv.org/abs/2401.1",
            }
        ],
        "gaps": [
            "Existing graph neural network evaluation does not cover nonlinear aggregation under privacy constraints."
        ],
        "generatedProblems": [
            {
                "title": "Private Nonlinear Graph Aggregation",
                "paragraph": "This study investigates privacy-preserving nonlinear graph aggregation.",
                "research_objective": "Compare private aggregation methods.",
            }
        ],
        "draft": "",
    }

    retrieved = tutor.retrieve_pipeline_context(
        "What privacy gap is identified for graph aggregation?",
        context,
    )
    labels = [chunk["label"] for chunk in retrieved]

    assert any("Privacy-Preserving" in label for label in labels)
    assert any("gap" in label.lower() for label in labels)


def test_tutor_uses_retrieved_context_in_llm_messages(monkeypatch):
    monkeypatch.setattr(tutor, "GROQ_API_KEY", "test-key")
    captured = {}

    def fake_completion(api_key, **kwargs):
        captured.update(kwargs)
        return type(
            "Response",
            (),
            {
                "choices": [
                    type(
                        "Choice",
                        (),
                        {
                            "message": type(
                                "Message",
                                (),
                                {"content": "The selected paper identifies privacy limitations [P1]."},
                            )()
                        },
                    )()
                ]
            },
        )()

    monkeypatch.setattr(tutor, "groq_chat_completion_with_fallback", fake_completion)

    response = tutor.groq_chat(
        "What privacy limitations exist?",
        [],
        {
            "topic": "Privacy graph learning",
            "selectedPapers": [
                {
                    "title": "Privacy-Preserving Graph Learning",
                    "abstract": "The paper reports privacy leakage in graph aggregation.",
                }
            ],
        },
    )

    assert "[P1]" in response
    evidence_prompt = captured["messages"][1]["content"]
    assert "Retrieved pipeline evidence" in evidence_prompt
    assert "Privacy-Preserving Graph Learning" in evidence_prompt


def test_tutor_fallback_does_not_generate_unverified_generic_answer():
    context = {
        "topic": "Graph Neural Networks",
        "selectedPapers": [
            {
                "title": "Graph Attention Methods",
                "abstract": "This study evaluates attention-based graph aggregation.",
            }
        ],
    }

    response = tutor.fallback_response(
        "What experimental result did the paper achieve?",
        context,
    )

    assert "[P1]" in response
    assert "retrieval-only summary" in response
    assert "24%" not in response


def test_tutor_chat_requires_pipeline_evidence_without_context():
    context = {}
    response = tutor.fallback_response("Explain my methodology", context)

    assert "No pipeline evidence is available" in response
    assert "Paper Finder" in response
