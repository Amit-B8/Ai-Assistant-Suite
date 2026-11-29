"""Environment configuration shared by the app and command-line helpers."""
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
JOURNALS_DIR = str(BASE_DIR / "journals")
QUIZZES_DIR = str(BASE_DIR / "quizzes")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "llama3")


@dataclass(frozen=True)
class Settings:
    provider: str = "ollama"
    model: str = "llama3"
    base_url: str = "http://localhost:11434"
    api_key: str = ""
    timeout: float = 120
    chunk_size: int = 6000
    chunk_overlap: int = 600
    retrieval_top_k: int = 3

    def __post_init__(self):
        if self.provider not in {"demo", "ollama", "openai_compatible"}:
            raise ValueError("LLM_PROVIDER must be demo, ollama, or openai_compatible.")
        if self.provider != "demo" and (not self.model.strip() or not self.base_url.startswith(("http://", "https://"))):
            raise ValueError("Set a model and a valid HTTP(S) LLM base URL.")
        if not 0 < self.timeout < float("inf"):
            raise ValueError("LLM_TIMEOUT must be positive and finite.")
        if self.chunk_size < 500 or not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("Require CHUNK_SIZE >= 500 and 0 <= CHUNK_OVERLAP < CHUNK_SIZE.")
        if not 1 <= self.retrieval_top_k <= 20:
            raise ValueError("RETRIEVAL_TOP_K must be between 1 and 20.")

    @classmethod
    def from_env(cls):
        provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
        default_url = (os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
                       if provider == "ollama" else "https://api.openai.com/v1")
        return cls(
            provider=provider,
            model=os.getenv("LLM_MODEL") or os.getenv("DEFAULT_MODEL", "llama3"),
            base_url=(os.getenv("LLM_BASE_URL") or default_url).rstrip("/"),
            api_key=os.getenv("LLM_API_KEY", ""),
            timeout=float(os.getenv("LLM_TIMEOUT", "120")),
            chunk_size=int(os.getenv("CHUNK_SIZE", "6000")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "600")),
            retrieval_top_k=int(os.getenv("RETRIEVAL_TOP_K", "3")),
        )
