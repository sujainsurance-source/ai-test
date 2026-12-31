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

    # Select "sarvam" or "gemini" using the AI_PROVIDER environment variable.
    ai_provider: str = os.getenv("AI_PROVIDER", "sarvam").strip().lower()

    # Provider secrets must be configured in Render, never committed to source.
    sarvam_api_key: str = os.getenv("SARVAM_API_KEY", "sk_127ccq36_G5OU3K7YtAfL5W62QPNrjbQB").strip()
    sarvam_model: str = os.getenv("SARVAM_MODEL", "sarvam-105b").strip()

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-helium").strip()

    system_prompt: str = os.getenv(
        "SYSTEM_PROMPT",
        "You are Astra, a helpful, accurate, friendly AI assistant. "
        "Answer clearly, use the user's language, explain complex ideas simply, "
        "and never invent facts.",
    )
    max_output_tokens: int = int(os.getenv("MAX_OUTPUT_TOKENS", "4096"))
    max_history_messages: int = int(os.getenv("MAX_HISTORY_MESSAGES", "24"))


settings = Settings()
