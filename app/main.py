"""Astra AI - Gemini Interactions API chatbot served with its frontend."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from google import genai

from config import settings

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"

app = FastAPI(title=settings.app_name, version="1.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=30000)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=100)


class ChatResponse(BaseModel):
    reply: str
    model: str


def get_client() -> genai.Client:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="Gemini API key is not configured. Add GEMINI_API_KEY in Render Environment.",
        )
    return genai.Client(api_key=settings.gemini_api_key)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "model": settings.gemini_model,
        "configured": bool(settings.gemini_api_key),
        "api": "Gemini Interactions API",
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    client = get_client()

    # The browser sends the conversation history. Convert it to a single
    # readable prompt so every request is stateless and needs no DB/session.
    conversation = []
    for item in payload.messages[-settings.max_history_messages:]:
        speaker = "User" if item.role == "user" else "Assistant"
        conversation.append(f"{speaker}: {item.content}")

    prompt = (
        f"System instructions:\n{settings.system_prompt}\n\n"
        "Conversation so far (continue by answering the latest user message):\n"
        + "\n\n".join(conversation)
    )

    try:
        interaction = client.interactions.create(
            model=settings.gemini_model,
            input=prompt,
            store=False,
        )
        answer = (interaction.output_text or "").strip()
        if not answer:
            raise RuntimeError("Gemini returned an empty response.")
        return ChatResponse(reply=answer, model=settings.gemini_model)
    except HTTPException:
        raise
    except Exception as exc:
        # Never return provider details or credentials to the browser.
        print(f"Gemini Interactions request failed: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=502,
            detail="Gemini request failed. Check the Render API key, model access, quota, and server logs.",
        ) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.app_env == "development",
    )
