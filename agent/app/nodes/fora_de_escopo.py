"""Redirect unsupported requests to store support."""

from app.state import AgentState


def refuse_request(_state: AgentState) -> dict:
    return {
        "answer": (
            "Posso ajudar com trocas, reclamações, horários e estoque da Maga's Store. "
            "Para outras solicitações, fale com o atendimento da loja."
        ),
        "sources": [],
    }
