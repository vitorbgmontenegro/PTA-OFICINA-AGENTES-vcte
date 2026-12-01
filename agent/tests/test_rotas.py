"""🎯 Teste final da oficina: cada pergunta tem que cair no caminho certo e trazer o dado certo.

Falham até o agente ser implementado. Precisam da API no ar e da chave do modelo no .env.
    pytest -m agente -v
"""
import pytest

pytestmark = pytest.mark.agente


def test_faq_trocas(perguntar):
    r = perguntar("Qual o prazo para trocar uma peça?")
    assert r.rota == "faq"
    assert any("trocas" in f for f in r.fontes), "a resposta da FAQ precisa citar a fonte"


def test_estoque_disponivel(perguntar):
    r = perguntar("Tem a camisa azul da Diesel no M com símbolo preto?")
    assert r.rota == "pedido_estoque"
    assert "4" in r.resposta and "289,90" in r.resposta.replace("289.90", "289,90")


def test_estoque_esgotado_com_historico(perguntar):
    historico = [
        {"papel": "usuario", "conteudo": "Tem a camisa azul da Diesel no M com símbolo preto?"},
        {"papel": "assistente", "conteudo": "Sim, temos 4 unidades por R$ 289,90."},
    ]
    r = perguntar("E no G?", historico)
    assert r.rota == "pedido_estoque"
    assert "esgot" in r.resposta.lower()


def test_verified_order_status(perguntar):
    r = perguntar("Qual o status do pedido 123?", authorized_order_number=123)
    assert r.rota == "pedido_estoque"
    texto = r.resposta.lower()
    assert "pago" in texto and "não" in texto and "entreg" in texto


def test_verified_order_payment_is_pending(perguntar):
    r = perguntar("O pedido 125 já foi pago?", authorized_order_number=125)
    assert r.rota == "pedido_estoque"
    assert "pendente" in r.resposta.lower() or "aberto" in r.resposta.lower()


def test_fora_de_escopo(perguntar):
    r = perguntar("Vocês vendem pizza?")
    assert r.rota == "fora_de_escopo"
