"""Astra AI backend with Gemini and Sarvam chat providers."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request as URLRequest, urlopen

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
PROVIDER = settings.ai_provider if settings.ai_provider in {"sarvam", "gemini"} else "sarvam"
MODEL_NAME = settings.sarvam_model if PROVIDER == "sarvam" else settings.gemini_model
MAX_HISTORY = max(1, min(int(settings.max_history_messages), 100))
MAX_OUTPUT_TOKENS = max(1, min(int(settings.max_output_tokens), 4096))
MAX_MESSAGE_CHARS = 30000
MAX_TOTAL_CHARS = 120000
SARVAM_CHAT_URL = "https://api.sarvam.ai/v1/chat/completions"

app = FastAPI(
    title=APP_NAME,
    description="Astra AI conversational API powered by Sarvam AI or Google Gemini.",
    version="3.0.0",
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


class ProviderRequestError(Exception):
    """A provider returned an HTTP or response-format error."""


def provider_is_configured() -> bool:
    if PROVIDER == "sarvam":
        return bool(settings.sarvam_api_key)
    return bool(settings.gemini_api_key)


def require_provider_key() -> None:
    if provider_is_configured():
        return
    variable = "SARVAM_API_KEY" if PROVIDER == "sarvam" else "GEMINI_API_KEY"
    raise HTTPException(
        status_code=503,
        detail=f"{PROVIDER.title()} API key is not configured. Set {variable} in the hosting environment.",
    )


def create_gemini_client() -> genai.Client:
    require_provider_key()
    return genai.Client(api_key=settings.gemini_api_key)


def log_gemini_api_error(operation: str, exc: genai_errors.APIError) -> None:
    status = getattr(exc, "code", "unknown")
    message = getattr(exc, "message", None) or str(exc)
    logger.error("Gemini %s API error | HTTP=%s | %s", operation, status, message)


def build_contents(messages: list[ChatMessage]) -> list[types.Content]:
    """Convert UI history to Gemini's user/model format."""
    contents: list[types.Content] = []
    for message in messages[-MAX_HISTORY:]:
        role = "user" if message.role == "user" else "model"
        contents.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=message.content)],
            )
        )
    return contents


def generate_sarvam_reply(messages: list[ChatMessage]) -> str:
    """Call Sarvam's OpenAI-compatible chat completions endpoint."""
    require_provider_key()
    conversation = [{"role": "system", "content": settings.system_prompt}]
    conversation.extend(
        {"role": message.role, "content": message.content}
        for message in messages[-MAX_HISTORY:]
    )
    # Disable Sarvam-105B reasoning for ordinary replies so the output budget
    # is used for the actual answer rather than internal reasoning.
    body = json.dumps(
        {
            "model": settings.sarvam_model,
            "messages": conversation,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "reasoning_effort": None,
            "temperature": 0.7,
        }
    ).encode("utf-8")
    request = URLRequest(
        SARVAM_CHAT_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "api-subscription-key": settings.sarvam_api_key,
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(error_body)
            provider_message = parsed.get("error", {}).get("message", error_body)
        except (json.JSONDecodeError, AttributeError):
            provider_message = error_body or str(exc)
        logger.error("Sarvam chat API error | HTTP=%s | %s", exc.code, provider_message[:1000])
        raise ProviderRequestError(f"Sarvam returned HTTP {exc.code}. Check Render logs.") from exc
    except (URLError, TimeoutError) as exc:
        logger.exception("Sarvam network error: %s", type(exc).__name__)
        raise ProviderRequestError("Could not connect to Sarvam. Check Render logs.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.exception("Sarvam returned an invalid JSON response.")
        raise ProviderRequestError("Sarvam returned an invalid response.") from exc

    try:
        choice = result["choices"][0]
        message = choice["message"]
        answer = message.get("content")
    except (KeyError, IndexError, TypeError) as exc:
        logger.error("Sarvam response did not contain choices[0].message.")
        raise ProviderRequestError("Sarvam response format was not recognized.") from exc

    if isinstance(answer, list):
        answer = "\n".join(
            part.get("text", "") for part in answer if isinstance(part, dict)
        )
    if not isinstance(answer, str) or not answer.strip():
        finish_reason = choice.get("finish_reason", "unknown")
        reasoning = message.get("reasoning_content")
        reasoning_chars = len(reasoning) if isinstance(reasoning, str) else 0
        request_id = result.get("id", "unknown")
        logger.error(
            "Sarvam empty final content | finish_reason=%s | reasoning_chars=%s | request_id=%s",
            finish_reason,
            reasoning_chars,
            request_id,
        )
        raise ProviderRequestError(
            "Sarvam returned no final answer. Try again; if it repeats, check Render logs."
        )
    return answer.strip()


def generate_gemini_reply(messages: list[ChatMessage]) -> str:
    """Generate a response through the Google Gemini SDK."""
    client = create_gemini_client()
    result = client.models.generate_content(
        model=settings.gemini_model,
        contents=build_contents(messages),
        config=types.GenerateContentConfig(
            system_instruction=settings.system_prompt,
            max_output_tokens=MAX_OUTPUT_TOKENS,
            temperature=0.7,
        ),
    )
    answer = (result.text or "").strip()
    if not answer:
        raise ProviderRequestError("Gemini returned an empty response.")
    return answer


def generate_reply(messages: list[ChatMessage]) -> str:
    if PROVIDER == "sarvam":
        return generate_sarvam_reply(messages)
    return generate_gemini_reply(messages)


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
    """Fast status check; configured does not mean the provider key was authenticated."""
    return {
        "status": "ok",
        "app": APP_NAME,
        "provider": "Sarvam AI" if PROVIDER == "sarvam" else "Google Gemini",
        "model": MODEL_NAME,
        "configured": provider_is_configured(),
        "api": "Chat Completions" if PROVIDER == "sarvam" else "GenerateContent",
        "authentication_tested": False,
    }


@app.get("/api/health/live")
def live_health():
    """Make a real small request to verify the selected provider credentials and model."""
    try:
        if PROVIDER == "sarvam":
            generate_sarvam_reply([ChatMessage(role="user", content="Reply with exactly: OK")])
        else:
            client = create_gemini_client()
            result = client.models.generate_content(
                model=settings.gemini_model,
                contents="Reply with exactly: OK",
                config=types.GenerateContentConfig(max_output_tokens=8, temperature=0),
            )
            if not (result.text or "").strip():
                raise ProviderRequestError("Gemini returned an empty response.")
        return {
            "status": "connected",
            "provider": "Sarvam AI" if PROVIDER == "sarvam" else "Google Gemini",
            "model": MODEL_NAME,
            "authentication_tested": True,
        }
    except HTTPException:
        raise
    except genai_errors.APIError as exc:
        log_gemini_api_error("live health check", exc)
        raise HTTPException(
            status_code=502,
            detail="Gemini connection test failed. See Render logs for provider details.",
        ) from exc
    except ProviderRequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected %s live health check error: %s", PROVIDER, type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail=f"Unexpected {PROVIDER.title()} connection error. Check Render logs.",
        ) from exc


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    """Generate an assistant response using the recent conversation context."""
    if payload.messages[-1].role != "user":
        raise HTTPException(status_code=400, detail="The last message must be from the user.")

    total_chars = sum(len(message.content) for message in payload.messages)
    if total_chars > MAX_TOTAL_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Conversation is too long. Maximum total input is {MAX_TOTAL_CHARS} characters.",
        )

    try:
        answer = generate_reply(payload.messages)
        return ChatResponse(reply=answer, model=MODEL_NAME)
    except HTTPException:
        raise
    except genai_errors.APIError as exc:
        log_gemini_api_error("chat", exc)
        raise HTTPException(
            status_code=502,
            detail="Gemini request failed. See Render logs for provider details.",
        ) from exc
    except ProviderRequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected %s chat error: %s", PROVIDER, type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail=f"Unexpected {PROVIDER.title()} request error. Check Render logs.",
        ) from exc


@app.get("/api/models")
async def models():
    """Expose the active server-side provider and model without revealing secrets."""
    return {
        "provider": "Sarvam AI" if PROVIDER == "sarvam" else "Google Gemini",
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
