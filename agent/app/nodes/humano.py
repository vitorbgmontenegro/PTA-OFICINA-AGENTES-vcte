"""Direct customer photos to store support."""

from app.state import AgentState


def answer_photo(_state: AgentState) -> dict:
    return {
        "answer": "Recebi a foto. Para que um atendente analise a peça, envie a imagem ao atendimento da loja.",
        "sources": [],
    }
