from app.config import Settings


def test_groq_model_default_and_env_override(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://syn:syn@localhost/syn")
    monkeypatch.setenv("NCBI_EMAIL", "test@example.org")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    assert Settings(_env_file=None).groq_model == "openai/gpt-oss-120b"
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-20b")
    assert Settings(_env_file=None).groq_model == "openai/gpt-oss-20b"
