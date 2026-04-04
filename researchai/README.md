# ResearchAI v2 — Production Deployment Guide

## Stack
- **Frontend**: Next.js 14 → Vercel (free)
- **Backend**: FastAPI → Railway or Render (free tier)
- **Database + Auth**: Supabase (free tier)

---

## Step 1 — Supabase Setup (5 min)

1. Go to https://supabase.com → New Project
2. Copy your **Project URL** and **anon key** (Settings → API)
3. Copy your **service_role key** (Settings → API → service_role)
4. Go to SQL Editor → paste contents of `supabase_schema.sql` → Run
5. Go to Authentication → Providers → enable **Google** and **GitHub**
   - For Google: create OAuth app at console.cloud.google.com
   - For GitHub: create OAuth app at github.com/settings/developers
   - Set redirect URL to: `https://your-project.supabase.co/auth/v1/callback`

---

## Step 2 — Deploy Backend to Railway (5 min)

1. Go to https://railway.app → New Project → Deploy from GitHub
2. Select the `researchai/backend` folder
3. Add environment variables:
   ```
   SUPABASE_URL=your_supabase_project_url
   SUPABASE_SERVICE_KEY=your_service_role_key
   HF_TOKEN=your_huggingface_token  (optional, get free at huggingface.co)
   ```
4. Railway auto-detects the Procfile and deploys
5. Copy your Railway URL (e.g. https://researchai-backend.railway.app)

---

## Step 3 — Deploy Frontend to Vercel (5 min)

1. Go to https://vercel.com → New Project → Import from GitHub
2. Select the `researchai/frontend` folder
3. Add environment variables:
   ```
   NEXT_PUBLIC_SUPABASE_URL=your_supabase_project_url
   NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
   NEXT_PUBLIC_API_URL=https://your-railway-url.railway.app
   ```
4. Deploy — Vercel gives you a `.vercel.app` URL instantly

---

## Local Development

### Backend
```bash
cd researchai/backend
pip install -r requirements.txt
uvicorn main:app --reload
```

### Frontend
```bash
cd researchai/frontend
npm install
npm run dev
```

---

## HuggingFace Token (optional but recommended)
Get a free token at https://huggingface.co/settings/tokens
Without it, the AI Tutor still works but may hit rate limits.
