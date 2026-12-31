"""Astra AI - secure Gemini-powered chatbot API."""
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from config import settings

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
app = FastAPI(title=settings.app_name, version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=30000)

class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=100)

class ChatResponse(BaseModel):
    reply: str
    model: str

def get_client():
    if not settings.gemini_api_key:
        raise HTTPException(status_code=503, detail="Gemini API key is not configured. Add GEMINI_API_KEY to your .env file.")
    return genai.Client(api_key=settings.gemini_api_key)

@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")

@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.app_name, "model": settings.gemini_model,
            "configured": bool(settings.gemini_api_key)}

@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    client = get_client()
    contents = []
    for item in payload.messages[-settings.max_history_messages:]:
        contents.append(types.Content(
            role="user" if item.role == "user" else "model",
            parts=[types.Part.from_text(text=item.content)]
        ))
    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=settings.system_prompt,
                temperature=settings.temperature,
                max_output_tokens=settings.max_output_tokens,
            ),
        )
        answer = response.text or "I couldn't generate a text response. Please try again."
        return ChatResponse(reply=answer, model=settings.gemini_model)
    except Exception as exc:
        # Do not expose provider internals or credentials to the browser.
        print(f"Gemini request failed: {type(exc).__name__}: {exc}")
        raise HTTPException(status_code=502, detail="Gemini request failed. Check your API key, model name, quota, and server logs.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.app_env == "development")
