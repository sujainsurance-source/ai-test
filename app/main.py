"""Astra AI — FastAPI backend for the Gemini chat interface."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from pydantic import BaseModel, Field, field_validator

from config import settings

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"

if not STATIC.is_dir():
    raise RuntimeError(f"Frontend static directory was not found: {STATIC}")

app = FastAPI(title=settings.app_name, version="1.4.0")
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=30000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message content cannot be blank.")
        return value


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=100)


class ChatResponse(BaseModel):
    reply: str
    model: str


def get_client() -> genai.Client:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="Gemini API key is not configured on the server.",
        )
    return genai.Client(api_key=settings.gemini_api_key)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    # This confirms configuration only; it does not make a live Gemini API call.
    return {
        "status": "ok",
        "app": settings.app_name,
        "model": settings.gemini_model,
        "configured": bool(settings.gemini_api_key),
        "api": "Gemini GenerateContent API",
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    if payload.messages[-1].role != "user":
        raise HTTPException(
            status_code=400,
            detail="The final conversation message must be from the user.",
        )

    client = get_client()
    recent_messages = payload.messages[-settings.max_history_messages :]

    # Preserve Gemini's native user/model roles rather than flattening the chat.
    contents = [
        {
            "role": "user" if item.role == "user" else "model",
            "parts": [{"text": item.content}],
        }
        for item in recent_messages
    ]

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=genai.types.GenerateContentConfig(
                system_instruction=settings.system_prompt,
                max_output_tokens=settings.max_output_tokens,
            ),
        )
        answer = (response.text or "").strip()
        if not answer:
            raise RuntimeError("Gemini returned an empty response.")
        return ChatResponse(reply=answer, model=settings.gemini_model)
    except Exception as exc:
        print(f"Gemini GenerateContent failed ({type(exc).__name__}): {exc}")
        raise HTTPException(
            status_code=502,
            detail=(
                "Gemini request failed. Check server logs for the provider "
                "error, API-key validity, model access, and quota."
            ),
        ) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.app_env == "development",
    )
