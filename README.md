# Astra AI — Gemini Helium Chatbot

A responsive full-stack AI chat app powered by Gemini Helium. The browser talks to a FastAPI backend; the Gemini API key stays on the server and is never sent to client-side JavaScript.

## Stack
- Frontend: HTML, CSS and JavaScript (no frontend build step)
- Backend: Python + FastAPI
- AI: Google Gemini through the official `google-genai` SDK
- Hosting: Render Web Service

## Features
- Responsive chat interface with prompt suggestions
- Multi-turn conversation context
- Central configuration in `config.py`
- Gemini Helium as the default model
- Server-side API key handling
- Configurable output-token and conversation-history limits
- Health endpoint at `/api/health`

## Run locally

1. Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows CMD:
```cmd
.venv\\Scripts\\activate
```

macOS/Linux:
```bash
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and set a valid Gemini API key:

```env
GEMINI_API_KEY=your_private_api_key
GEMINI_MODEL=gemini-helium
```

4. Start the app:

```bash
python -m app.main
```

Open `http://127.0.0.1:8000`.

## Deploy on Render

1. Open the Render Dashboard and create or select a **Web Service** connected to this repository.
2. Set the build command to `pip install -r requirements.txt`.
3. Set the start command to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
4. In **Environment**, add:
   - `GEMINI_API_KEY` — a valid private Gemini API key (required)
   - `GEMINI_MODEL` — `gemini-helium` (optional; this is the default)
   - `MAX_OUTPUT_TOKENS` — default `4096`
   - `MAX_HISTORY_MESSAGES` — default `24`
   - `SYSTEM_PROMPT` — optional assistant behavior instruction
5. Save changes and deploy the latest commit.
6. Open the service URL and check `/api/health`. The `configured` field should be `true`.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Private API key | Required; no hardcoded fallback |
| `GEMINI_MODEL` | Gemini model ID | `gemini-helium` |
| `SYSTEM_PROMPT` | Assistant behavior | Built-in Astra prompt |
| `MAX_OUTPUT_TOKENS` | Output token ceiling | `4096` |
| `MAX_HISTORY_MESSAGES` | Recent messages included in each request | `24` |
| `APP_NAME` | Application title | `Astra AI` |
| `APP_ENV` | Runtime environment | `production` |
| `HOST` / `PORT` | Local server bind | `0.0.0.0` / `8000` |

The model must be enabled for the Google project associated with the API key. Model access, quota and pricing are controlled by Google.

## API endpoints

- `GET /api/health` — app status, selected model and whether an API key is configured. It never returns the key.
- `POST /api/chat` — JSON body: `{"messages":[{"role":"user","content":"Hello"}]}`

## Security and production notes

- Never put the API key in `static/app.js`, HTML, or any client-exposed variable.
- Never commit `.env` or a real API key.
- Rotate any API key that has been pasted into chat, logs, screenshots or public repositories.
- Before opening the app to the public, add authentication, per-user rate limits, abuse protection, monitoring and a privacy policy.
- Chat history is currently held by the browser and is not persisted in a database.
