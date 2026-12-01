"""Read and validate the fields the agent needs from the store API."""

from typing import Literal

from langchain.tools import tool
from pydantic import BaseModel, Field, ValidationError

from app import api_client
from app.api_client import api_get


class StockItem(BaseModel):
    quantity: int = Field(validation_alias="quantidade", strict=True, ge=0)
    price: float = Field(validation_alias="preco", strict=True, ge=0, allow_inf_nan=False)


class _StockResponse(BaseModel):
    items: list[StockItem] = Field(validation_alias="itens")


class OrderStatus(BaseModel):
    number: int = Field(validation_alias="numero", strict=True, gt=0)
    payment: Literal["pago", "pendente"] = Field(validation_alias="status_pagamento")
    delivery: Literal["entregue", "nao_entregue"] = Field(validation_alias="status_entrega")


@tool
def lookup_stock(
    product: str,
    brand: str | None = None,
    color: str | None = None,
    size: str | None = None,
    print_description: str | None = None,
) -> list[StockItem] | None:
    """Read stock and prices for a clothing product and any specified variation."""
    filters = {
        "produto": product,
        "marca": brand,
        "cor": color,
        "tamanho": size,
        "estampa": print_description,
    }
    payload = api_get("/api/estoque", {key: value for key, value in filters.items() if value})
    if not isinstance(payload, dict) or "erro" in payload:
        return None
    try:
        return _StockResponse.model_validate(payload).items
    except ValidationError:
        return None


def lookup_order_status(
    order_number: int, *, authorized_order_number: int | None
) -> OrderStatus | Literal["unauthorized", "not_found", "unavailable"]:
    """Read payment and delivery only for an order authorized by the caller."""
    if (
        type(order_number) is not int
        or type(authorized_order_number) is not int
        or order_number <= 0
        or order_number != authorized_order_number
    ):
        return "unauthorized"

    payload = api_get(f"/api/pedidos/{order_number}")
    if not isinstance(payload, dict):
        return "unavailable"
    if payload.get("status") == 404:
        return "not_found"
    if "erro" in payload:
        return "unavailable"
    try:
        status = OrderStatus.model_validate(payload)
    except ValidationError:
        return "unavailable"
    return status if status.number == order_number else "unavailable"


def record_verified_payment(
    boleto_code: str, order_number: int, verified_code: str | None
) -> Literal["recorded", "already_paid", "not_found", "unavailable", "unverified"]:
    """Record a boleto after a trusted caller confirms its payment and order."""
    if type(order_number) is not int or order_number <= 0 or boleto_code != verified_code:
        return "unverified"

    payload = api_client.api_post("/api/pedidos/boleto/pagar", {"boleto_codigo": boleto_code})
    if not isinstance(payload, dict):
        return "unavailable"
    if payload.get("status") == 404:
        return "not_found"
    if payload.get("pedido") != order_number:
        return "unavailable"
    if payload.get("ok") is True and payload.get("status") == "pago":
        return "recorded"
    if payload.get("status") == 409 and payload.get("motivo") == "ja_pago":
        return "already_paid"
    return "unavailable"
