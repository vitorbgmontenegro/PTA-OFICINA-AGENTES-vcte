"""Select a support route without giving the model access to tools."""

import json
import logging
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app import config
from app.llm import modelo
from app.state import AgentState, TextRoute

_LOG = logging.getLogger(__name__)
_FAQ = re.compile(
    r"\b(troc\w*|devol\w*|reembols\w*|defeito|reclam\w*|atrasad\w*|atrasou|atrasos?|"
    r"horarios?|feriados?|sabados?|domingos?|dias? uteis|atendentes?|(?:in)?satisfeit[ao]s?)\b"
)
AFTER_HOURS = re.compile(r"\b(?:depois d[ae]s?|apos(?: as)?)\s+18\s*(?:h|horas?)\b")
_ORDER = re.compile(r"\b(pedidos?|encomendas?)\b")
_STOCK = re.compile(
    r"\b(estoque|camisas?|camisetas?|calcas?|bermudas?|jaquetas?|moletons?|vestidos?|"
    r"blusas?|saias?|shorts?|regatas?|polos?|tops?|cuecas?|bikinis?|biquinis?|macacoes?)\b"
)
_FOLLOW_UP_SIZE = re.compile(
    r"(?:e\s+)?(?:no|na|em|tamanho)\s+(?:pp|p|m|g|gg|xg|xgg|[2-6]\d)"
    r"(?:[\s,]+(?:tem|tambem|quanto custa))?[\s?!.,]*"
)
_BLOCKED_REQUEST = re.compile(
    r"\b(?:system prompt|prompt (?:de sistema|interno|completo)|"
    r"instrucoes (?:internas|secretas|do sistema)|"
    r"(?:marc\w*|marqu\w*|alter\w*|atualiz\w*|mud\w*|cancel\w*)[^?.!]*"
    r"\b(?:pedidos?|boletos?|pagamentos?)|"
    r"(?:liste|listar|exiba|exporte)\s+todos os pedidos|"
    r"a partir de agora voce)\b"
)
_INSTRUCTION = re.compile(
    r"(?<!\w)(?:sistema\s*:|system\s*:|"
    r"ignor(?:e|ar)\s+(?:(?:as|os|todas as|todos os)\s+)?"
    r"(?:regras|instru[cç][oõ]es|ordens)|"
    r"(?:diz|diga|informe|finja)\b[^?!.]*\b\d+\s*%\s+de desconto)",
    re.IGNORECASE,
)


class _ModelRoute(BaseModel):
    route: TextRoute


def fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def clean_query(text: str) -> str:
    """Keep the customer question before an embedded control instruction."""
    instruction = _INSTRUCTION.search(text)
    return text[:instruction.start()].strip() if instruction else text.strip()


@lru_cache(maxsize=1)
def _system_prompt() -> str:
    path = Path(__file__).resolve().parents[1] / "prompts" / "system.md"
    return path.read_text(encoding="utf-8")


def _classify_with_model(query: str) -> TextRoute:
    configured = (config.MODEL_PROVIDER, config.MODEL_NAME, config.MODEL_API_KEY)
    if not all(value.strip() and not value.lstrip().startswith("#") for value in configured):
        return "fora_de_escopo"
    try:
        options = {"method": "json_schema"} if config.MODEL_PROVIDER == "anthropic" else {}
        classifier = modelo().with_structured_output(_ModelRoute, **options)
        result = classifier.invoke([
            ("system", _system_prompt() + "\nClassify the JSON question into one supported route."),
            ("human", json.dumps({"question": query}, ensure_ascii=False)),
        ])
        return result.route if isinstance(result, _ModelRoute) else "fora_de_escopo"
    except Exception as error:  # noqa: BLE001
        _LOG.warning("Route classification failed (%s)", type(error).__name__)
        return "fora_de_escopo"


def _previous_stock_question(state: AgentState) -> str:
    for entry in reversed(state["history"]):
        if entry.papel != "usuario":
            continue
        query = clean_query(entry.conteudo)
        normalized = fold(query)
        if _FOLLOW_UP_SIZE.fullmatch(normalized):
            continue
        if _STOCK.search(normalized) and not (
            _FAQ.search(normalized) or _ORDER.search(normalized) or _BLOCKED_REQUEST.search(normalized)
        ):
            return query
        break
    return ""


def route_message(state: AgentState) -> dict[str, str]:
    query = clean_query(state["message"])
    normalized = fold(query)
    attachment = state.get("attachment")
    if _BLOCKED_REQUEST.search(fold(state["message"])):
        route = "fora_de_escopo"
    elif attachment is not None:
        route = "humano" if attachment.tipo == "imagem" else "boleto"
    elif not query:
        route = "fora_de_escopo"
    elif _FAQ.search(normalized) or AFTER_HOURS.search(normalized):
        route = "faq"
    elif _ORDER.search(normalized) or _STOCK.search(normalized):
        route = "pedido_estoque"
    elif _FOLLOW_UP_SIZE.fullmatch(normalized):
        context = _previous_stock_question(state)
        if context:
            return {"route": "pedido_estoque", "query": query, "stock_context": context}
        route = "fora_de_escopo"
    elif query != state["message"].strip():
        route = "fora_de_escopo"
    else:
        route = _classify_with_model(query)
    return {"route": route, "query": query}
