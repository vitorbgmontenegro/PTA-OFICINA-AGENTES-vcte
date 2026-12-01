"""Answer policy questions using retrieved FAQ passages."""

import json
import logging
import re

from pydantic import BaseModel

from app import config
from app.llm import modelo
from app.nodes.router import _system_prompt, fold
from app.rag.index import Passage, read_faq, search_faq
from app.state import AgentState

_LOG = logging.getLogger(__name__)

_NO_ANSWER = (
    "Não encontrei essa informação nas orientações da loja. "
    "O atendimento da loja pode ajudar."
)
_ASSISTANT_HOURS = re.compile(r"O assistente virtual[^.!?]*\b24 horas[.!?]", re.IGNORECASE)


def _saturday_hours(passage: Passage, passages: list[Passage]) -> str:
    answer = passage.answer.removeprefix("Sim, ").split(". ", 1)[0].rstrip(".")
    answer = f"Aos sábados, o atendimento funciona {answer}."
    for other in passages:
        if other.source == passage.source and (availability := _ASSISTANT_HOURS.search(other.answer)):
            return f"{answer} {availability.group()}"
    return answer


_READ_ALL_FILES = (
    "\nAnswer the JSON question using only the FAQ files in the JSON document. "
    "Read every file before deciding. Set found to false if no file covers the question. "
    "Otherwise write a short answer in Brazilian Portuguese, without adding facts, "
    "and list in sources the exact source of each file used."
)


class _FaqAnswer(BaseModel):
    found: bool
    answer: str
    sources: list[str]


def _model_configured() -> bool:
    settings = (config.MODEL_PROVIDER, config.MODEL_NAME, config.MODEL_API_KEY)
    return all(value.strip() and not value.lstrip().startswith("#") for value in settings)


def ask_model_over_all_files(question: str, passages: list[Passage]) -> dict | None:
    """Let the model read every FAQ file when the keyword search finds nothing."""
    if not passages or not _model_configured():
        return None
    files: dict[str, list[dict[str, str]]] = {}
    for passage in passages:
        files.setdefault(passage.source, []).append(
            {"question": passage.question, "answer": passage.answer}
        )
    document = [{"source": source, "sections": sections} for source, sections in files.items()]
    try:
        options = {"method": "json_schema"} if config.MODEL_PROVIDER == "anthropic" else {}
        reader = modelo().with_structured_output(_FaqAnswer, **options)
        result = reader.invoke([
            ("system", _system_prompt() + _READ_ALL_FILES),
            ("human", json.dumps({"question": question, "faq_files": document}, ensure_ascii=False)),
        ])
    except Exception as error:  # noqa: BLE001
        _LOG.warning("FAQ reading failed (%s)", type(error).__name__)
        return None
    if not isinstance(result, _FaqAnswer) or not result.found or not result.answer.strip():
        return None
    sources = [source for source in dict.fromkeys(result.sources) if source in files]
    if not sources:
        return None
    return {"answer": result.answer.strip(), "sources": sources}


def answer_faq(state: AgentState) -> dict:
    question = state.get("query", state["message"])
    passages = read_faq()
    passage = search_faq(question, passages)
    if passage is None:
        return ask_model_over_all_files(question, passages) or {"answer": _NO_ANSWER, "sources": []}

    answer = passage.answer.removeprefix("Consulte o status do pedido pelo chat. ")
    asked = fold(question)
    if "sabado" in fold(passage.question) and "domingo" in asked and "sabado" not in asked:
        answer = " ".join(s for s in re.split(r"(?<=[.!?])\s+", answer) if "domingo" in fold(s)) or answer
    elif "sabado" in fold(passage.question) and answer.startswith("Sim, das "):
        answer = _saturday_hours(passage, passages)
    return {"answer": answer, "sources": [passage.source]}
