import pytest
from src.config import Settings


@pytest.mark.parametrize("changes", [
    {"provider": "unknown"}, {"timeout": 0}, {"timeout": float("nan")},
    {"chunk_size": 10}, {"chunk_overlap": 6000}, {"retrieval_top_k": 0},
    {"base_url": "invalid"}, {"model": ""},
])
def test_invalid_settings(changes):
    with pytest.raises(ValueError):
        Settings(**changes)


def test_environment_overrides_and_legacy_fallback(monkeypatch):
    for name in ("LLM_MODEL", "LLM_BASE_URL", "CHUNK_SIZE", "CHUNK_OVERLAP", "LLM_TIMEOUT", "RETRIEVAL_TOP_K"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("DEFAULT_MODEL", "legacy")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:1234")
    assert Settings.from_env().model == "legacy"
    assert Settings.from_env().base_url == "http://localhost:1234"
    monkeypatch.setenv("LLM_MODEL", "new")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.com/v1/")
    assert Settings.from_env().model == "new"
    assert Settings.from_env().base_url == "https://example.com/v1"
