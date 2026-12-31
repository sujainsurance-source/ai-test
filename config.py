"""Central application configuration. Secrets are loaded from environment variables."""
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Astra AI")
    app_env: str = os.getenv("APP_ENV", "development")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "AQ.Ab8RN6J4F6Ir1Mu4ROSbeEu8HsN-XQxD9WYjulp0_x0rkMIFxA")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    system_prompt: str = os.getenv(
        "SYSTEM_PROMPT",
        "You are Astra, a helpful, accurate, friendly AI assistant. Answer clearly, "
        "use the user's language, explain complex ideas simply, and never invent facts."
    )
    max_output_tokens: int = int(os.getenv("MAX_OUTPUT_TOKENS", "4096"))
    temperature: float = float(os.getenv("TEMPERATURE", "0.7"))
    max_history_messages: int = int(os.getenv("MAX_HISTORY_MESSAGES", "24"))

settings = Settings()
