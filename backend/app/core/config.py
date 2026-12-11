from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "ChemVision AI"
    environment: str = "development"
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'chemvision.db').as_posix()}"
    datasets_dir: Path = BACKEND_DIR.parent / "datasets"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    jwt_secret: str = "change-me-in-production-please-use-a-long-random-secret"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    refresh_token_days: int = 7

    # AI provider: auto | local | openai | gemini | offline
    #   auto  -> the private local model if LOCAL_LLM_BASE_URL is set, otherwise the offline verified engine.
    #   External APIs (openai/gemini) are refused unless ALLOW_EXTERNAL_LLM=true (spec: private inference only).
    ai_provider: str = "auto"
    allow_external_llm: bool = False
    # Private inference server (vLLM / Ollama / llama.cpp — any OpenAI-compatible /v1 endpoint on the private network)
    local_llm_base_url: str = ""
    local_llm_model: str = "chemvision-qwen3"
    local_llm_api_key: str = ""          # internal auth token shared only between backend and inference server
    local_llm_timeout_seconds: float = 120.0
    local_llm_disable_thinking: bool = True  # Qwen3: answer directly, no <think> block
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    ai_timeout_seconds: float = 30.0
    ai_max_output_tokens: int = 1800
    ai_rate_limit_per_minute: int = 20

    # Private file storage for generated PPTX files, assets and previews (never inside the DB).
    storage_dir: Path = BACKEND_DIR / "storage"
    presentation_jobs_inline: bool = False   # tests: run jobs synchronously
    presentation_previews: bool = True       # LibreOffice previews when available
    max_presentation_jobs: int = 2

    # RAG
    rag_embedding_model: str = "BAAI/bge-m3"
    rag_embeddings_enabled: bool = False      # dense vectors need the model downloaded (sentence-transformers)
    rag_reranker_model: str = "BAAI/bge-reranker-v2-m3"
    rag_reranker_enabled: bool = False

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
