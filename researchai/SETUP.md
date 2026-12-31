# ResearchAI Setup Guide

Complete setup instructions for the ResearchAI student companion.

## Prerequisites

- **Python 3.11+** (for backend)
- **Node.js 18+** (for frontend)
- **pdflatex** (optional, for PDF generation — or use Overleaf)

## Backend Setup

1. Navigate to backend:
```bash
cd researchai/backend
```

2. Create and activate a virtual environment, then install the pinned dependencies:

**Windows (PowerShell):**
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux/Mac:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install from the locked dependency snapshot:
```bash
python -m pip install -r requirements.lock.txt
```

`requirements.txt` lists direct dependencies. `requirements.lock.txt` pins the full resolved package set used by this virtual environment.

3. **(Optional but recommended)** Get a free Groq API key for AI-powered paper generation:
   - Visit https://console.groq.com/keys
   - Create an account (free)
   - Generate an API key
   - Set it as an environment variable:

**Windows (PowerShell):**
```powershell
$env:GROQ_API_KEY="your_key_here"
```

**Linux/Mac:**
```bash
export GROQ_API_KEY="your_key_here"
```

4. Start the backend:
```bash
uvicorn main:app --reload --port 8000
```

Backend will run on `http://localhost:8000`

## Frontend Setup

1. Navigate to frontend:
```bash
cd researchai/frontend
```

2. Install dependencies:
```bash
npm install
```

3. Configure environment (`.env` file should already exist with Supabase credentials)

4. Start the dev server:
```bash
npm run dev
```

Frontend will run on `http://localhost:3000`

## Usage

1. Open `http://localhost:3000` in your browser
2. Sign up / Log in with Supabase auth
3. Navigate through the 4-step research workflow:
   - **Step 1:** Paper Finder — search arXiv
   - **Step 2:** Gap Identifier — TF-IDF analysis
   - **Step 3:** Problem Generator — research questions
   - **Step 4:** Draft Generator — IEEE paper with AI content

## Features

### With Groq API Key (Recommended)
- AI-generated paper sections using llama-3.3-70b
- Context-aware content based on your problem statement and references
- Professional academic writing style
- ~30 seconds generation time

### Without Groq API Key
- Template-based sections with your problem statement injected
- Still produces valid IEEE LaTeX
- Instant generation

## Troubleshooting

### Backend won't start
- Check Python version: `python --version` (needs 3.11+)
- Verify all dependencies installed: `pip list | grep -E "fastapi|uvicorn|groq"`

### Frontend won't start
- Check Node version: `node --version` (needs 18+)
- Clear cache: `rm -rf .next node_modules && npm install`

### PDF download returns .tex file
- Install LaTeX: https://www.latex-project.org/get/
- Or upload the .tex file to https://overleaf.com for online compilation

### "Search failed" error
- Ensure backend is running on port 8000
- Check `NEXT_PUBLIC_API_URL` in `frontend/.env`

## API Documentation

Once backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
