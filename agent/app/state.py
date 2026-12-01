"""State passed between the customer support graph nodes."""

from typing import Literal, TypedDict

from typing_extensions import NotRequired

from app.schemas import Anexo, ChatRequest, MensagemHistorico

TextRoute = Literal["faq", "pedido_estoque", "fora_de_escopo"]
Route = Literal[TextRoute, "humano", "boleto"]


class AgentState(TypedDict):
    message: str
    history: list[MensagemHistorico]
    route: Route
    answer: str
    sources: list[str]
    attachment: NotRequired[Anexo]
    query: NotRequired[str]
    stock_context: NotRequired[str]


def create_state(request: ChatRequest) -> AgentState:
    state: AgentState = {
        "message": request.mensagem,
        "history": list(request.historico),
        "route": "fora_de_escopo",
        "answer": "",
        "sources": [],
    }
    if request.anexo is not None:
        state["attachment"] = request.anexo
    return state
