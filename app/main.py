"""Astra AI backend.

FastAPI + Google Gen AI SDK. The Gemini API key is read only from
environment-backed settings and is never returned to the browser.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field, field_validator

from config import settings

logger = logging.getLogger("astra.api")

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"

if not STATIC_DIR.is_dir():
    raise RuntimeError(f"Static directory does not exist: {STATIC_DIR}")
if not (STATIC_DIR / "index.html").is_file():
    raise RuntimeError(f"Frontend entry file does not exist: {STATIC_DIR / 'index.html'}")

APP_NAME = settings.app_name
MODEL_NAME = settings.gemini_model
MAX_HISTORY = max(1, min(int(settings.max_history_messages), 100))
MAX_OUTPUT_TOKENS = max(1, min(int(settings.max_output_tokens), 65536))
MAX_MESSAGE_CHARS = 30000
MAX_TOTAL_CHARS = 120000

app = FastAPI(
    title=APP_NAME,
    description="Astra AI conversational API powered by Google Gemini.",
    version="2.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)

    @field_validator("content")
    @classmethod
    def reject_blank_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot be blank.")
        return value


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    messages: list[ChatMessage] = Field(min_length=1, max_length=100)


class ChatResponse(BaseModel):
    reply: str
    model: str


def create_gemini_client() -> genai.Client:
    """Create a server-side Gemini client using the configured secret."""
    api_key = settings.gemini_api_key
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="Gemini API key is not configured. Set GEMINI_API_KEY in the hosting environment.",
        )
    return genai.Client(api_key=api_key)


def log_gemini_api_error(operation: str, exc: genai_errors.APIError) -> None:
    """Log provider status and message without exposing credentials to clients."""
    status = getattr(exc, "code", "unknown")
    message = getattr(exc, "message", None) or str(exc)
    logger.error("Gemini %s API error | HTTP=%s | %s", operation, status, message)


def build_contents(messages: list[ChatMessage]) -> list[types.Content]:
    """Convert the UI's user/assistant history to Gemini's user/model format."""
    selected = messages[-MAX_HISTORY:]
    contents: list[types.Content] = []

    for message in selected:
        role = "user" if message.role == "user" else "model"
        contents.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=message.content)],
            )
        )
    return contents


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    favicon_path = STATIC_DIR / "favicon.ico"
    if favicon_path.is_file():
        return FileResponse(favicon_path)
    raise HTTPException(status_code=404, detail="Favicon not found.")


@app.get("/api/health")
async def health():
    """Fast status check. 'configured' does not mean the key was authenticated."""
    return {
        "status": "ok",
        "app": APP_NAME,
        "model": MODEL_NAME,
        "configured": bool(settings.gemini_api_key),
        "provider": "Google Gemini",
        "api": "GenerateContent",
        "authentication_tested": False,
    }


@app.get("/api/health/live")
def live_health():
    """Perform a real minimal Gemini request to verify credentials and model access."""
    client = create_gemini_client()
    try:
        result = client.models.generate_content(
            model=MODEL_NAME,
            contents="Reply with exactly: OK",
            config=types.GenerateContentConfig(
                max_output_tokens=8,
                temperature=0,
            ),
        )
        reply = (result.text or "").strip()
        if not reply:
            raise RuntimeError("Gemini returned no text.")
        return {
            "status": "connected",
            "provider": "Google Gemini",
            "model": MODEL_NAME,
            "authentication_tested": True,
        }
    except HTTPException:
        raise
    except genai_errors.APIError as exc:
        log_gemini_api_error("live health check", exc)
        raise HTTPException(
            status_code=502,
            detail="Gemini connection test failed. See Render logs for the provider status and message.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected Gemini live health check error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="Unexpected Gemini connection error. Check Render logs.",
        ) from exc


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    """Generate an assistant response using the recent conversation context."""
    if payload.messages[-1].role != "user":
        raise HTTPException(
            status_code=400,
            detail="The last message must be from the user.",
        )

    total_chars = sum(len(message.content) for message in payload.messages)
    if total_chars > MAX_TOTAL_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Conversation is too long. Maximum total input is {MAX_TOTAL_CHARS} characters.",
        )

    client = create_gemini_client()
    contents = build_contents(payload.messages)

    try:
        result = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=settings.system_prompt,
                max_output_tokens=MAX_OUTPUT_TOKENS,
                temperature=0.7,
            ),
        )

        answer = (result.text or "").strip()
        if not answer:
            logger.warning("Gemini returned an empty response.")
            raise HTTPException(
                status_code=502,
                detail="Gemini returned an empty response. Please try again.",
            )

        return ChatResponse(reply=answer, model=MODEL_NAME)

    except HTTPException:
        raise
    except genai_errors.APIError as exc:
        log_gemini_api_error("chat", exc)
        raise HTTPException(
            status_code=502,
            detail="Gemini request failed. See Render logs for the provider status and message.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected Gemini chat error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="Unexpected Gemini request error. Check Render logs.",
        ) from exc


@app.get("/api/models")
async def models():
    """Expose the configured model only; users cannot override server policy."""
    return {
        "provider": "Google Gemini",
        "configured_model": MODEL_NAME,
        "available": [MODEL_NAME],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.app_env.lower() == "development",
    )
