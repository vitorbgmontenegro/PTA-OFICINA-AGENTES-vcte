"""Answer read-only order and stock questions with validated store API data."""

import re
from dataclasses import dataclass

from langgraph.runtime import Runtime

from app.state import AgentState
from app.tools.api_tools import lookup_order_status, lookup_stock

_ORDER = re.compile(r"\b(?:pedidos?|encomendas?)\b", re.IGNORECASE)
_ORDER_NUMBER = re.compile(
    r"\b(?:pedidos?|encomendas?)\s*(?:(?:n[uú]mero|n[º°o.])\s*)?#?\s*([0-9]{1,12})\b",
    re.IGNORECASE,
)
_PRODUCT = re.compile(
    r"\b(camisetas?|camisas?|calças?(?: jeans)?|bermudas?|jaquetas?(?: jeans)?|moletons?|"
    r"vestidos?|blusas?|saias?|shorts|regatas?|polos?|tops?|cuecas?|biqu[ií]nis?|macacões?)\b",
    re.IGNORECASE,
)
_COLOR = re.compile(
    r"\b(azul(?: claro| escuro)?|branc[ao]|pret[ao]|vermelh[ao]|verde|rosa|rox[ao]|cinza|"
    r"amarel[ao]|bege|marrom|laranja|estampad[ao])\b",
    re.IGNORECASE,
)
_SIZE = re.compile(
    r"\b(?:(?i:(?:(?:no|na|em)\s+tamanho|tamanho|no|na|em)\s+(pp|p|m|g|gg|xg|xgg|[2-6][0-9]))|"
    r"(PP|P|M|G|GG|XG|XGG))\b"
)
_PRINT = re.compile(
    r"\b(?:com\s+(?:a\s+)?)?((?:s[ií]mbolo|logo|estampa|listras?|floral|rebites|lavagem|"
    r"lis[ao]|bordado)\b[^,?.!;]*)",
    re.IGNORECASE,
)
_QUESTION_TAIL = re.compile(
    r"\s+(?:voc[eê]s?|tem|t[eê]m|h[aá]|em estoque|dispon[ií]ve(?:l|is))\b.*$", re.IGNORECASE
)
_BRAND = re.compile(r"[\w'’-]+(?:\s+[\w'’-]+){0,3}")
_STOCK_SOURCE = "api/estoque"
_ORDER_ACCESS_REQUIRED = (
    "Para consultar o status, é preciso confirmar a titularidade do pedido. "
    "Por favor, fale com o atendimento da loja."
)


@dataclass(frozen=True)
class OrderAccess:
    """Order access and any confirmed payment supplied outside the chat payload."""

    order_number: int
    verified_boleto_code: str | None = None


def _size(question: str) -> str | None:
    match = _SIZE.search(question)
    return (match[1] or match[2]).upper() if match else None


def _print_description(text: str) -> str:
    text = _QUESTION_TAIL.sub("", _SIZE.sub("", text))
    return text.strip()[:60]


def _stock_filters(question: str) -> dict | None:
    question = question.split("?", 1)[0]
    product = _PRODUCT.search(question)
    if not product:
        return None

    descriptors = question[product.end():]
    print_match = _PRINT.search(descriptors)
    if print_match:
        descriptors = descriptors[:print_match.start()]
    color = _COLOR.search(descriptors)
    brand = _COLOR.sub("", _SIZE.sub("", descriptors)).split(",", 1)[0].strip()
    brand = re.sub(r"^(?:d[aeo]|marca)\s+|\s+(?:em estoque|dispon[ií]vel).*", "", brand, flags=re.IGNORECASE)
    name = product.group().lower()
    if name != "shorts":
        name = re.sub(r"s(?=\s|$)", "", name)
    return {
        "product": name,
        "brand": brand if _BRAND.fullmatch(brand) and len(brand) <= 60 else None,
        "color": color.group().lower() if color else None,
        "size": _size(question),
        "print_description": _print_description(print_match[1]) if print_match else None,
    }


def _answer_stock(question: str, context: str | None) -> dict:
    filters = _stock_filters(context or question)
    if not filters:
        return {"answer": "Qual é a peça que você quer consultar no estoque?", "sources": []}
    if context:
        filters["size"] = _size(question)

    items = lookup_stock.invoke(filters)
    if items is None:
        return {"answer": "Não consegui consultar o estoque agora. Tente novamente.", "sources": []}
    if not items:
        answer = "Não encontrei essa peça com as características informadas."
    elif len(items) > 1:
        answer = "Encontrei mais de uma opção. Qual marca, cor, tamanho ou estampa você procura?"
    else:
        item = items[0]
        price = f"{item.price:,.2f}".translate(str.maketrans({",": ".", ".": ","}))
        if item.quantity == 0:
            answer = "Esse modelo está esgotado na variação consultada."
        else:
            units = "unidade" if item.quantity == 1 else "unidades"
            answer = f"Temos {item.quantity} {units} em estoque, por R$ {price} cada."
    return {"answer": answer, "sources": [_STOCK_SOURCE]}


def _answer_order(question: str, access: OrderAccess | None) -> dict:
    if access is None:
        return {"answer": _ORDER_ACCESS_REQUIRED, "sources": []}
    match = _ORDER_NUMBER.search(question)
    if not match:
        return {"answer": "Qual é o número do pedido que você quer consultar?", "sources": []}
    number = int(match[1])
    status = lookup_order_status(number, authorized_order_number=access.order_number)
    if status == "unauthorized":
        return {"answer": _ORDER_ACCESS_REQUIRED, "sources": []}
    if status == "not_found":
        return {"answer": "Não encontrei esse pedido. Confira o número informado.", "sources": []}
    if status == "unavailable":
        return {"answer": "Não consegui consultar o pedido agora. Tente novamente.", "sources": []}

    payment = "O pedido está pago." if status.payment == "pago" else "O pagamento está pendente."
    delivery = "O pedido já foi entregue." if status.delivery == "entregue" else "O pedido ainda não foi entregue."
    return {"answer": f"{payment} {delivery}", "sources": [f"api/pedidos/{number}"]}


def answer_order_stock(state: AgentState, runtime: Runtime[OrderAccess]) -> dict:
    question = state.get("query", state["message"])
    if _ORDER.search(question):
        return _answer_order(question, runtime.context)
    return _answer_stock(question, state.get("stock_context"))
