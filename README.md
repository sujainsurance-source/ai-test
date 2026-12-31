# Astra AI — Gemini Chatbot

A responsive full-stack AI chat workspace powered by Google's Gemini API. The browser talks to a FastAPI backend; the Gemini API key stays on the server and is never sent to client-side JavaScript.

## Stack
- Frontend: HTML, CSS and JavaScript (no frontend build step)
- Backend: Python + FastAPI
- AI: Google Gemini via the `google-genai` SDK
- Hosting: Vercel FastAPI/Python Functions

## Features
- Responsive chat workspace with prompt suggestions
- Gemini multi-turn chat context
- Central settings in `config.py` with environment-variable overrides
- Server-side API key handling and health endpoint
- Configurable model, system prompt, temperature, output tokens and history length
- Vercel configuration: `vercel.json`; Vercel detects the FastAPI app in `app/main.py`

## Run locally

1. Create a virtual environment:

```bash
python -m venv .venv
```

2. Activate it (Windows PowerShell):

```powershell
.venv\\Scripts\\Activate.ps1
```

On macOS/Linux:

```bash
source .venv/bin/activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env` and set `GEMINI_API_KEY` using a key from Google AI Studio.
5. Start the app:

```bash
python -m app.main
```

Open `http://127.0.0.1:8000`.

## Deploy to Vercel

1. Push this repository to GitHub (the `main` branch is the deployment branch).
2. Sign in to Vercel and choose **Add New → Project**.
3. Import `sujainsurance-source/ai-test` from GitHub.
4. Keep the project root as the repository root and use the FastAPI framework preset (or let Vercel detect it). Vercel detects the `app` instance in `app/main.py`; the existing `StaticFiles` mount serves the frontend assets.
5. In **Project → Settings → Environment Variables**, add:
   - `GEMINI_API_KEY` — your private Gemini API key (required)
   - `GEMINI_MODEL` — a model ID enabled for your Google AI Studio project (optional; default `gemini-2.5-flash`)
   - `SYSTEM_PROMPT` — optional assistant instruction
   - `TEMPERATURE` — optional, default `0.7`
   - `MAX_OUTPUT_TOKENS` — optional, default `4096`
   - `MAX_HISTORY_MESSAGES` — optional, default `24`
6. Apply the variables to the Production environment (and Preview if desired), save, then redeploy.
7. Open the Vercel deployment URL. Check `/api/health`; `configured` should be `true` when the key is present.

**Important:** Never put the Gemini key in `static/app.js`, HTML, or any `NEXT_PUBLIC_`/client-exposed variable. Do not commit `.env`.

## Configuration reference

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Private API key | Required |
| `GEMINI_MODEL` | Gemini model ID | `gemini-2.5-flash` |
| `SYSTEM_PROMPT` | Assistant behavior | Built-in Astra prompt |
| `TEMPERATURE` | Response variation | `0.7` |
| `MAX_OUTPUT_TOKENS` | Output token ceiling | `4096` |
| `MAX_HISTORY_MESSAGES` | Recent messages sent per request | `24` |
| `HOST` / `PORT` | Local server bind | `127.0.0.1` / `8000` |

Use a model ID currently available to your Google AI Studio project. Model availability, quotas and pricing are controlled by Google and can change.

## API endpoints

- `GET /api/health` — application status and whether a key is configured (never returns the key)
- `POST /api/chat` — JSON body: `{"messages":[{"role":"user","content":"Hello"}]}`

## Current limitations and production hardening

Chat history currently lives in browser memory and is not saved to a database. Before offering this publicly to multiple users, add authentication, per-user rate limits/quotas, abuse protection, monitoring and a privacy policy. Vercel Functions are not a persistent database; use a managed database if durable accounts or chat history are required.
