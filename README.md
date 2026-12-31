# Astra AI — Gemini Chatbot

A polished, responsive AI chat workspace powered by Google's Gemini API. The Gemini key is stored only on the Python server and is never sent to the browser.

## Features
- Responsive premium dark UI with chat suggestions and conversation view
- Gemini-powered multi-turn chat with bounded conversation context
- Central configuration in `config.py` and environment-variable overrides
- Server-side API key handling, health endpoint, friendly error handling
- Adjustable model, temperature, output-token and system-prompt settings
- No frontend build step required

## Setup

**1. Create and activate a virtual environment**

Windows PowerShell:
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```

**3. Configure Gemini**
Copy `.env.example` to `.env` and set `GEMINI_API_KEY` to your key from Google AI Studio. Never commit the real `.env` file.

**4. Run**
```bash
python -m app.main
```
Open http://127.0.0.1:8000

## Configuration

All settings are in `config.py`, with environment variables taking precedence:

| Variable | Purpose | Default |
|---|---|---|
| GEMINI_API_KEY | Secret API key | required |
| GEMINI_MODEL | Gemini model ID | gemini-2.5-flash |
| SYSTEM_PROMPT | Assistant behavior | helpful assistant |
| TEMPERATURE | Response creativity (0–2) | 0.7 |
| MAX_OUTPUT_TOKENS | Response length ceiling | 4096 |
| MAX_HISTORY_MESSAGES | Recent messages sent per request | 24 |
| HOST / PORT | Local server bind | 127.0.0.1 / 8000 |

Use a model ID currently available to your Google AI Studio project. Model availability, quotas and pricing depend on Google's current API terms.

## API
- `GET /api/health` — app and key-configuration status (does not reveal the key)
- `POST /api/chat` — accepts `{"messages":[{"role":"user","content":"Hello"}]}`

## Production notes
Before public deployment, add authentication, per-user rate limiting, request quotas, HTTPS, persistent encrypted chat storage if needed, and monitoring. Do not expose this server publicly with unrestricted API access. The current chat history is held in browser memory and is not persisted.
