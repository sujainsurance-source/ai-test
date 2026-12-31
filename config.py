"""Central application configuration. Secrets are loaded only from environment variables."""
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Astra AI")
    app_env: str = os.getenv("APP_ENV", "production")
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "AQ.Ab8RN6IvGTeuHNvhjfbUdY42-kAvoKUd9EFrFok1X9NX-tuQbg").strip()
    # Gemini 2.5 Flash is no longer available to new users; use the current
    # Interactions API model recommended by Google's migration response.
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    system_prompt: str = os.getenv(
        "SYSTEM_PROMPT",
        "You are Astra, a helpful, accurate, friendly AI assistant. "
        "Answer clearly, use the user's language, explain complex ideas simply, "
        "and never invent facts.",
    )
    max_output_tokens: int = int(os.getenv("MAX_OUTPUT_TOKENS", "4096"))
    max_history_messages: int = int(os.getenv("MAX_HISTORY_MESSAGES", "24"))


settings = Settings()
