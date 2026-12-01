from unittest.mock import Mock

import pytest

from app import llm


@pytest.mark.parametrize(
    ("provider", "name", "options"),
    [
        ("anthropic", "claude-sonnet-5-5", {}),
        ("anthropic", "claude-sonnet-4-6", {"temperature": 0.2}),
        ("openai", "test-model", {"temperature": 0.2}),
    ],
)
def test_model_factory_uses_provider_compatible_temperature(monkeypatch, provider, name, options):
    monkeypatch.setattr(llm.config, "MODEL_PROVIDER", provider)
    monkeypatch.setattr(llm.config, "MODEL_NAME", name)
    monkeypatch.setattr(llm.config, "MODEL_API_KEY", "test-key")
    factory = Mock()
    monkeypatch.setattr(llm, "init_chat_model", factory)
    llm.modelo.cache_clear()
    try:
        llm.modelo()
    finally:
        llm.modelo.cache_clear()

    factory.assert_called_once_with(
        name, model_provider=provider, api_key="test-key", **options
    )
