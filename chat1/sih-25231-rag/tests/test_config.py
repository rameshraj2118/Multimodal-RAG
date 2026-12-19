import pytest

from api.app.config import load_settings


def test_local_llm_mode_and_upload_limit_read_from_environment(monkeypatch) -> None:
    """Resolve local model configuration and low-memory upload bounds."""
    monkeypatch.setenv("LLM_MODE", "local")
    monkeypatch.setenv("MAX_UPLOAD_MB", "12")
    monkeypatch.setenv("LOCAL_LLM_MODEL", "llama3.2:1b")

    configuration = load_settings()

    assert configuration.llm_mode == "local"
    assert configuration.max_upload_bytes == 12 * 1024 * 1024
    assert configuration.local_llm_model == "llama3.2:1b"


def test_invalid_llm_mode_is_rejected(monkeypatch) -> None:
    """Reject misspelled modes rather than silently selecting a provider."""
    monkeypatch.setenv("LLM_MODE", "offline-ish")

    with pytest.raises(ValueError, match="LLM_MODE"):
        load_settings()


def test_cloud_vision_requires_explicit_upload_consent_and_model(
    monkeypatch,
) -> None:
    """Keep cloud image processing opt-in and require a named vision endpoint."""
    monkeypatch.setenv("VISION_MODE", "cloud")
    monkeypatch.setenv("VISION_ALLOW_UPLOAD", "false")
    monkeypatch.setenv("VISION_API_KEY", "vision-key")
    monkeypatch.setenv("VISION_MODEL", "vision-model")

    with pytest.raises(ValueError, match="VISION_ALLOW_UPLOAD"):
        load_settings()

    monkeypatch.setenv("VISION_ALLOW_UPLOAD", "true")
    configuration = load_settings()

    assert configuration.vision_mode == "cloud"
    assert configuration.vision_allow_upload is True
    assert configuration.vision_api_key == "vision-key"
    assert configuration.vision_model == "vision-model"


def test_retrieval_and_chunk_limits_are_validated(monkeypatch) -> None:
    """Reject resource settings outside the bounded operational range."""
    monkeypatch.setenv("CHUNK_TOKENS", "100")
    monkeypatch.setenv("CHUNK_OVERLAP_TOKENS", "100")

    with pytest.raises(ValueError, match="CHUNK_TOKENS"):
        load_settings()

    monkeypatch.setenv("CHUNK_OVERLAP_TOKENS", "10")
    monkeypatch.setenv("RETRIEVAL_TOP_K", "41")

    with pytest.raises(ValueError, match="RETRIEVAL_TOP_K"):
        load_settings()
