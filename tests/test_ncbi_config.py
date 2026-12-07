from app.ingestion.pubmed import _base_params
from app.config import settings


def test_ncbi_identity_comes_from_settings(monkeypatch):
    monkeypatch.setattr(settings, "ncbi_email", "researcher@example.org")
    monkeypatch.setattr(settings, "ncbi_tool", "syn-eval")
    assert _base_params()["email"] == "researcher@example.org"
    assert _base_params()["tool"] == "syn-eval"
