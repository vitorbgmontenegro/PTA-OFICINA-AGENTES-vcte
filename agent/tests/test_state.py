from app import state
from app.schemas import ChatRequest


def test_initial_state_has_independent_defaults():
    first = state.create_state(ChatRequest())
    second = state.create_state(ChatRequest())

    assert first == {
        "message": "",
        "history": [],
        "route": "fora_de_escopo",
        "answer": "",
        "sources": [],
    }
    assert first["history"] is not second["history"]
    assert first["sources"] is not second["sources"]


def test_initial_state_carries_the_message_and_history():
    request = ChatRequest(
        mensagem="E no G?",
        historico=[{"papel": "usuario", "conteudo": "Tem camisa azul no M?"}],
    )

    initial_state = state.create_state(request)

    assert initial_state["message"] == request.mensagem
    assert initial_state["history"] == request.historico
    assert initial_state["history"] is not request.historico
