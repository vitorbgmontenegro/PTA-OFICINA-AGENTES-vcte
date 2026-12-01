"""Read a boleto PDF and apply payment only with trusted verification."""

import re
from base64 import b64decode
from io import BytesIO

from langgraph.runtime import Runtime
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.nodes.pedido_estoque import OrderAccess
from app.schemas import Anexo
from app.state import AgentState
from app.tools.api_tools import record_verified_payment

_MAX_PDF_BYTES = 5 * 1024 * 1024
_PAYMENT_LINE = re.compile(
    r"(?<![0-9])(?:[0-9]{47,48}|"
    r"[0-9]{5}\.?[0-9]{5}\s+[0-9]{5}\.?[0-9]{6}\s+[0-9]{5}\.?[0-9]{6}\s+[0-9]\s+[0-9]{14}|"
    r"(?:[0-9]{11}\s*[-.]\s*[0-9]\s*){3}[0-9]{11}\s*[-.]\s*[0-9])(?![0-9])"
)
_VERIFY_WITH_STORE = (
    "Identifiquei a linha digitável no PDF. Envie o comprovante ao atendimento da loja "
    "para confirmar o pagamento."
)


def _read_payment_line(attachment: Anexo | None) -> str | None:
    if (
        attachment is None
        or attachment.mime != "application/pdf"
        or len(attachment.base64) > 4 * ((_MAX_PDF_BYTES + 2) // 3)
    ):
        return None
    try:
        pdf = b64decode(attachment.base64, validate=True)
        if not pdf.startswith(b"%PDF-") or len(pdf) > _MAX_PDF_BYTES:
            return None
        reader = PdfReader(BytesIO(pdf))
        if reader.is_encrypted or len(reader.pages) > 20:
            return None
        lines = {
            re.sub(r"[^0-9]", "", candidate)
            for page in reader.pages
            for candidate in _PAYMENT_LINE.findall(page.extract_text() or "")
        }
    except (PyPdfError, OSError, RecursionError, ValueError):
        return None
    return lines.pop() if len(lines) == 1 else None


def answer_boleto(state: AgentState, runtime: Runtime[OrderAccess]) -> dict:
    code = _read_payment_line(state.get("attachment"))
    if code is None:
        return {"answer": "Envie um PDF legível com a linha digitável de um único boleto.", "sources": []}
    access = runtime.context
    if access is None:
        return {"answer": _VERIFY_WITH_STORE, "sources": []}

    result = record_verified_payment(code, access.order_number, access.verified_boleto_code)
    if result == "unverified":
        return {"answer": _VERIFY_WITH_STORE, "sources": []}
    answers = {
        "recorded": "O pagamento foi registrado no pedido.",
        "already_paid": "O pagamento já consta como registrado.",
        "not_found": "Não encontrei o boleto vinculado ao pedido.",
        "unavailable": "Não consegui confirmar o registro agora. Fale com o atendimento da loja.",
    }
    sources = ["api/pedidos/boleto/pagar"] if result in {"recorded", "already_paid"} else []
    return {"answer": answers[result], "sources": sources}
