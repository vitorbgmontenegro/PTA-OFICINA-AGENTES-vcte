"""Turn a follow-up message into a standalone question using the conversation."""

import json
import logging

from pydantic import BaseModel

from app import config
from app.llm import modelo
from app.nodes.router import _BLOCKED_REQUEST, _system_prompt, clean_query, fold
from app.state import AgentState

_LOG = logging.getLogger(__name__)
_RECENT_ENTRIES = 6
_MAX_ENTRY_CHARS = 500
_MAX_QUESTION_CHARS = 300
_REWRITE = (
    "\nRewrite the customer's latest message as one standalone question in Brazilian "
    "Portuguese, filling in what it refers to from the JSON conversation (product, brand, "
    "color, size, print, order number, or policy topic). If the message already stands "
    "alone, return it unchanged. Do not answer it, and do not add requests the customer "
    "did not make."
)


class _StandaloneQuestion(BaseModel):
    question: str


def _model_configured() -> bool:
    settings = (config.MODEL_PROVIDER, config.MODEL_NAME, config.MODEL_API_KEY)
    return all(value.strip() and not value.lstrip().startswith("#") for value in settings)


def resolve_follow_up(state: AgentState) -> dict:
    message = state["message"]
    if not state["history"] or state.get("attachment") is not None or not message.strip():
        return {}
    if clean_query(message) != message.strip() or _BLOCKED_REQUEST.search(fold(message)):
        return {}
    if not _model_configured():
        return {}

    conversation = [
        {"role": entry.papel, "text": entry.conteudo[:_MAX_ENTRY_CHARS]}
        for entry in state["history"][-_RECENT_ENTRIES:]
    ]
    try:
        options = {"method": "json_schema"} if config.MODEL_PROVIDER == "anthropic" else {}
        rewriter = modelo().with_structured_output(_StandaloneQuestion, **options)
        result = rewriter.invoke([
            ("system", _system_prompt() + _REWRITE),
            ("human", json.dumps({"conversation": conversation, "latest_message": message}, ensure_ascii=False)),
        ])
    except Exception as error:  # noqa: BLE001
        _LOG.warning("Follow-up rewrite failed (%s)", type(error).__name__)
        return {}

    question = result.question.strip() if isinstance(result, _StandaloneQuestion) else ""
    if not question or len(question) > _MAX_QUESTION_CHARS:
        return {}
    return {"message": question}
