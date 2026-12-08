from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    qdrant_url: str = "http://localhost:6333"
    qdrant_trials_collection: str = "syn_trials"
    qdrant_papers_collection: str = "syn_papers"
    redis_url: str = "redis://localhost:6379"
    internal_api_url: str = "http://localhost:8000"
    ncbi_email: str
    ncbi_tool: str = "syn-agent"
    ncbi_api_key: str = ""
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_revision: str | None = None
    embedding_device: str | None = None
    embedding_dim: int = 384
    retrieval_strategy: str = "dense"
    retrieval_candidates: int = 30
    rerank_enabled: bool = True
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_revision: str | None = None
    evidence_floor: float = 0.40
    allowed_origins: str = "http://localhost:3000"
    environment: str = "development"
    enable_scheduler: bool = False
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    qdrant_ema_collection: str = "syn_ema"
    notion_token: str = ""
    notion_reports_db_id: str = ""
    discord_webhook_url: str = ""
    # Vision AI
    vision_provider: str = "groq"
    openai_api_key: str = ""
    vision_max_figures_per_pdf: int = 10
    vision_dpi: int = 150
    qdrant_figures_collection: str = "syn_figures"

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
