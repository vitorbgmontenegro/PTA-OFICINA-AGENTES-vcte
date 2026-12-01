"""Answer policy questions using retrieved FAQ passages."""

import re

from app.nodes.router import fold
from app.rag.index import Passage, read_faq, search_faq
from app.state import AgentState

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


def answer_faq(state: AgentState) -> dict:
    question = state.get("query", state["message"])
    passages = read_faq()
    passage = search_faq(question, passages)
    if passage is None:
        return {"answer": _NO_ANSWER, "sources": []}

    answer = passage.answer.removeprefix("Consulte o status do pedido pelo chat. ")
    if "sabado" in fold(passage.question) and answer.startswith("Sim, das "):
        answer = _saturday_hours(passage, passages)
    return {"answer": answer, "sources": [passage.source]}
