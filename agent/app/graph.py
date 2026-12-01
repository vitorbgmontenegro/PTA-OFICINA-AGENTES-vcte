"""Connect the support routes and preserve the web chat response contract."""

from functools import lru_cache
from operator import itemgetter

from langgraph.graph import END, START, StateGraph

from app.nodes.boleto import answer_boleto
from app.nodes.contexto import resolve_follow_up
from app.nodes.faq_rag import answer_faq
from app.nodes.fora_de_escopo import refuse_request
from app.nodes.humano import answer_photo
from app.nodes.pedido_estoque import OrderAccess, answer_order_stock
from app.nodes.router import route_message
from app.schemas import ChatRequest, ChatResponse
from app.state import AgentState, create_state


@lru_cache(maxsize=1)
def construir_grafo():
    graph = StateGraph(AgentState, context_schema=OrderAccess)
    handlers = {
        "faq": answer_faq,
        "pedido_estoque": answer_order_stock,
        "fora_de_escopo": refuse_request,
        "humano": answer_photo,
        "boleto": answer_boleto,
    }
    graph.add_node("contexto", resolve_follow_up)
    graph.add_node("router", route_message)
    for route, handler in handlers.items():
        graph.add_node(route, handler)
        graph.add_edge(route, END)
    graph.add_edge(START, "contexto")
    graph.add_edge("contexto", "router")
    graph.add_conditional_edges(
        "router",
        itemgetter("route"),
        {route: route for route in handlers},
    )
    return graph.compile()


def responder(
    req: ChatRequest, *, authorized_order_number: int | None = None, verified_boleto_code: str | None = None
) -> ChatResponse:
    """Accept order and payment verification from a trusted application caller."""
    access = (
        OrderAccess(authorized_order_number, verified_boleto_code) if authorized_order_number is not None else None
    )
    result = construir_grafo().invoke(create_state(req), context=access)
    return ChatResponse(resposta=result["answer"], fontes=result["sources"], rota=result["route"])
