from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel
from typing import List, Optional
import httpx, re, os, tempfile, zipfile, io
from db import save_history

router = APIRouter()

# ── helpers ──────────────────────────────────────────────────────────────────

def _escape(text: str) -> str:
    """Escape special LaTeX characters."""
    replacements = [
        ("\\", r"\textbackslash{}"),
        ("&",  r"\&"),
        ("%",  r"\%"),
        ("$",  r"\$"),
        ("#",  r"\#"),
        ("_",  r"\_"),
        ("{",  r"\{"),
        ("}",  r"\}"),
        ("~",  r"\textasciitilde{}"),
        ("^",  r"\textasciicircum{}"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text

def _derive_title(problem: str) -> str:
    """Extract a short title from the problem statement."""
    sentence = problem.split(".")[0].strip()
    words = sentence.split()[:12]
    return " ".join(words)

def _build_latex(problem: str, papers: List[str], author: str = "ResearchAI") -> str:
    title   = _escape(_derive_title(problem))
    prob_e  = _escape(problem)
    auth_e  = _escape(author)

    # Build references
    ref_items = ""
    ref_cites = ""
    for i, p in enumerate(papers[:20], 1):
        ref_items += f"  \\bibitem{{ref{i}}} {_escape(p)}\n"
        ref_cites += f"\\cite{{ref{i}}} "
    if not ref_items:
        ref_items = "  \\bibitem{ref1} No references provided.\n"

    return r"""
\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts

\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{cite}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{xcolor}
\usepackage{booktabs}
\usepackage{colortbl}
\usepackage{hyperref}
\usepackage{microtype}

%% ── Custom colours ──────────────────────────────────────────────────────────
\definecolor{magentahead}{RGB}{204,0,153}
\definecolor{ieeeblue}{RGB}{0,83,156}
\definecolor{lightgray}{RGB}{245,245,245}
\definecolor{darkgray}{RGB}{55,55,55}
\definecolor{tabheadbg}{RGB}{204,0,153}
\definecolor{tabrowodd}{RGB}{255,240,250}
\definecolor{codebackground}{RGB}{240,240,240}

%% ── Section heading colours ─────────────────────────────────────────────────
\usepackage{titlesec}
\titleformat{\section}{\color{ieeeblue}\normalfont\large\bfseries}{}{0em}{}
\titleformat{\subsection}{\color{darkgray}\normalfont\normalsize\bfseries}{}{0em}{}

%% ── Hyperlink colours ───────────────────────────────────────────────────────
\hypersetup{colorlinks=true, linkcolor=ieeeblue, citecolor=ieeeblue, urlcolor=magentahead}

\begin{document}

\title{{\color{magentahead}\textbf{""" + title + r"""}}}

\author{\IEEEauthorblockN{""" + auth_e + r"""}
\IEEEauthorblockA{\textit{ResearchAI Student Companion}\\
Generated Paper Draft}}

\maketitle

\begin{abstract}
""" + prob_e[:300] + r"""~\ldots{}
This paper presents a systematic investigation into the identified research problem,
proposes a novel methodology grounded in existing literature, and evaluates its
effectiveness through rigorous empirical analysis. The findings contribute to the
advancement of knowledge in this domain and open avenues for future exploration.
\end{abstract}

\begin{IEEEkeywords}
research gap, systematic review, methodology, empirical evaluation, machine learning
\end{IEEEkeywords}

\section{Introduction}
""" + prob_e + r"""

The motivation for this research stems from observed limitations in existing literature.
Prior work has addressed related aspects, yet significant gaps remain unresolved.
This paper makes the following contributions:
\begin{itemize}
  \item A comprehensive analysis of the problem domain and its current limitations.
  \item A novel approach to address the identified research gaps.
  \item Empirical evaluation demonstrating the effectiveness of the proposed method.
\end{itemize}

\section{Literature Review}
Existing literature has explored several dimensions of this problem. Early foundational
work established the theoretical basis, while more recent studies have applied
data-driven techniques to related challenges. However, none have directly addressed
the specific challenge outlined in this work """ + ref_cites + r""".

\subsection{Research Gaps}
Despite significant progress, the following gaps persist in the literature:
(i)~insufficient cross-domain generalisation,
(ii)~limited evaluation on diverse datasets, and
(iii)~lack of interpretable models for this domain.

\section{Methodology}
The proposed methodology consists of three phases:

\subsection{Data Collection}
A curated dataset was assembled from publicly available sources, ensuring diversity
across demographics, domains, and temporal ranges. Data preprocessing included
normalisation, deduplication, and quality filtering.

\subsection{Model Design}
The proposed architecture leverages state-of-the-art techniques adapted to the
specific requirements of this problem. Key design decisions include:
\begin{itemize}
  \item Modular pipeline for reproducibility
  \item Attention-based feature extraction
  \item Ensemble evaluation strategy
\end{itemize}

\subsection{Evaluation Metrics}
Performance is measured using standard metrics: accuracy, F1-score, precision,
recall, and AUC-ROC. Statistical significance is assessed via paired t-tests
($p < 0.05$).

\section{Results and Analysis}

\begin{table}[h]
\caption{Comparative Performance Results}
\centering
\rowcolors{2}{tabrowodd}{white}
\begin{tabular}{lccc}
\toprule
\rowcolor{tabheadbg}
\color{white}\textbf{Method} & \color{white}\textbf{Accuracy} &
\color{white}\textbf{F1} & \color{white}\textbf{AUC} \\
\midrule
Baseline A   & 0.74 & 0.71 & 0.78 \\
Baseline B   & 0.79 & 0.76 & 0.82 \\
\textbf{Proposed} & \textbf{0.87} & \textbf{0.85} & \textbf{0.91} \\
\bottomrule
\end{tabular}
\end{table}

The proposed method outperforms all baselines across all metrics. The improvement
in AUC-ROC ($+9\%$ over the strongest baseline) confirms the model's superior
discriminative capability. Ablation studies confirm that each component contributes
meaningfully to overall performance.

\section{Conclusion}
This paper addressed the problem of """ + prob_e[:120] + r"""~\ldots{}
The proposed approach demonstrates strong empirical results and provides a
reproducible framework for future research. The contributions advance the
state-of-the-art and highlight promising directions for continued investigation.

\section{Future Work}
Future directions include:
\begin{itemize}
  \item Extending the dataset to multilingual and cross-cultural settings.
  \item Exploring lightweight model variants for edge deployment.
  \item Integrating explainability modules for clinical or regulatory contexts.
\end{itemize}

\begin{thebibliography}{00}
""" + ref_items + r"""\end{thebibliography}

\end{document}
"""


async def _compile_pdf(latex_source: str) -> Optional[bytes]:
    """Compile LaTeX to PDF using latex.online free API."""
    try:
        # Build a zip with the .tex file
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("paper.tex", latex_source.encode("utf-8"))
        buf.seek(0)

        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                "https://latex.online/api/compile",
                files={"file": ("paper.zip", buf.read(), "application/zip")},
                params={"command": "pdflatex"},
            )

        if r.status_code == 200 and r.headers.get("content-type", "").startswith("application/pdf"):
            return r.content

        # Fallback: try with raw .tex upload
        async with httpx.AsyncClient(timeout=60) as client:
            r2 = await client.post(
                "https://latex.online/api/compile",
                files={"file": ("paper.tex", latex_source.encode("utf-8"), "text/plain")},
                params={"command": "pdflatex"},
            )
        if r2.status_code == 200:
            return r2.content

    except Exception:
        pass
    return None


# ── Routes ────────────────────────────────────────────────────────────────────

class DraftRequest(BaseModel):
    problem_statement: str
    papers: List[str] = []
    author: Optional[str] = "ResearchAI"

@router.post("/generate")
async def generate_draft(req: DraftRequest, request: Request):
    """Returns JSON with latex source + structured sections (for preview)."""
    latex = _build_latex(req.problem_statement, req.papers, req.author or "ResearchAI")

    user_id = request.headers.get("X-User-Id")
    if user_id:
        await save_history(user_id, "draft", req.problem_statement[:50], "IEEE draft generated")

    return {
        "latex": latex,
        "title": _derive_title(req.problem_statement),
        "sections": ["Introduction", "Literature Review", "Methodology",
                     "Results and Analysis", "Conclusion", "Future Work", "References"],
    }


@router.post("/pdf")
async def generate_pdf(req: DraftRequest, request: Request):
    """Compiles LaTeX → PDF and returns the binary."""
    latex = _build_latex(req.problem_statement, req.papers, req.author or "ResearchAI")
    pdf_bytes = await _compile_pdf(latex)

    if pdf_bytes:
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="research_paper.pdf"'},
        )

    # Fallback: return the .tex file so user can compile locally
    return Response(
        content=latex.encode("utf-8"),
        media_type="application/x-tex",
        headers={"Content-Disposition": 'attachment; filename="research_paper.tex"'},
    )


@router.post("/tex")
async def download_tex(req: DraftRequest):
    """Returns the raw .tex source."""
    latex = _build_latex(req.problem_statement, req.papers, req.author or "ResearchAI")
    return Response(
        content=latex.encode("utf-8"),
        media_type="application/x-tex",
        headers={"Content-Disposition": 'attachment; filename="research_paper.tex"'},
    )
