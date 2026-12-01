import httpx
import pytest

from app import config
from app.graph import responder
from app.schemas import ChatRequest


def _agente_pronto() -> str | None:
    """Return the reason to skip the live tests, if a prerequisite is missing."""
    model_settings = (config.MODEL_PROVIDER, config.MODEL_NAME, config.MODEL_API_KEY)
    if any(not value.strip() or value.lstrip().startswith("#") for value in model_settings):
        return "configure MODEL_PROVIDER, MODEL_NAME, and MODEL_API_KEY in .env"
    try:
        httpx.get(f"{config.API_URL}/api/health", timeout=3).raise_for_status()
    except httpx.HTTPError:
        return f"suba a API antes (npm run dev:api) — {config.API_URL} não respondeu"
    return None


@pytest.fixture
def perguntar():
    """Send a customer message with optional order authorization from the test harness."""
    motivo = _agente_pronto()
    if motivo:
        pytest.skip(motivo)

    def ask(message: str, history: list[dict] | None = None, *, authorized_order_number: int | None = None):
        request = ChatRequest(mensagem=message, historico=history or [])
        return responder(request, authorized_order_number=authorized_order_number)

    return ask


@pytest.fixture(autouse=True)
def _faq_sem_modelo_real(request, monkeypatch):
    """Offline tests never call the real model when reading the FAQ files."""
    if request.node.get_closest_marker("agente") is None:
        from app.nodes import contexto, faq_rag

        monkeypatch.setattr(faq_rag, "_model_configured", lambda: False)
        monkeypatch.setattr(contexto, "_model_configured", lambda: False)
