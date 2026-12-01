"""Retrieve policy passages from the store's Markdown FAQ."""

import math
import re
from dataclasses import dataclass

from app import config
from app.nodes.router import AFTER_HOURS, clean_query, fold

_SECTION = re.compile(r"^##[ \t]+(.+?)[ \t]*$", re.MULTILINE)
_NON_PROSE = re.compile(r"<!--.*?-->|^ *\x60{3}.*?^ *\x60{3}[^\n]*", re.MULTILINE | re.DOTALL)
_TERM = re.compile(r"[a-z]{2,}")
_STOP_WORDS = frozenset({
    "aos", "ainda", "agora", "algum", "com", "como", "consigo", "da", "das", "de", "depois", "dia", "dias",
    "do", "dos", "ela", "ele", "em", "era", "essa", "eu", "faz", "fazem", "fazer", "falar", "foi",
    "hora", "horas", "ja", "la", "loja", "me", "meu", "minha", "muito", "na", "nas", "no", "nos",
    "nossa", "onde", "ontem", "os", "para", "pelo", "pode", "podem", "por", "posso", "pra", "qual",
    "quando", "que", "quero", "se", "sem", "seu", "sua", "tem", "tenho", "ter", "uma", "uns", "voce",
    "voces",
})
_TERM_FORMS = {
    "abra": "faco",
    "abrir": "faco",
    "atendem": "atendimento",
    "atendente": "atendimento",
    "atendentes": "atendimento",
    "atraso": "atrasado",
    "atrasou": "atrasado",
    "chegou": "entrega",
    "devolver": "devolucao",
    "devolvida": "devolucao",
    "funcionamento": "horario",
    "insatisfeita": "satisfeito",
    "insatisfeito": "satisfeito",
    "satisfeita": "satisfeito",
    "registrar": "faco",
    "reembolso": "devolucao",
    "reclamacoes": "reclamacao",
    "reclamar": "reclamacao",
    "troca": "trocar",
    "trocada": "trocar",
    "trocadas": "trocar",
    "trocas": "trocar",
}


@dataclass(frozen=True)
class Passage:
    question: str
    answer: str
    source: str


def read_faq() -> list[Passage]:
    passages = []
    for path in sorted(config.FAQ_DIR.glob("*.md")):
        if not path.is_file() or path.is_symlink():
            continue
        markdown = _NON_PROSE.sub("", path.read_text(encoding="utf-8"))
        sections = _SECTION.split(markdown)
        for question, content in zip(sections[1::2], sections[2::2], strict=True):
            if clean_query(question) != question.strip():
                continue
            lines = [clean_query(line) for line in content.splitlines()]
            answer = " ".join(line for line in lines if line)
            if answer:
                passages.append(Passage(question, answer, f"faq/{path.name}"))
    return passages


def _terms(text: str) -> set[str]:
    normalized = re.sub(r"\b(?:quanto tempo|quantos dias|em ate)\b", "prazo", fold(text))
    normalized = re.sub(r"\bpolitica d[ae] trocas?\b", "prazo trocar", normalized)
    normalized = AFTER_HOURS.sub("posatendimento", normalized)
    return {
        _TERM_FORMS.get(word, word.removesuffix("s") if len(word) > 3 else word)
        for word in _TERM.findall(normalized)
        if word not in _STOP_WORDS
    }


def search_faq(question: str, passages: list[Passage]) -> Passage | None:
    query = _terms(question)
    indexed = [(passage, _terms(passage.question), _terms(passage.answer)) for passage in passages]
    # A word found in few passages tells the topics apart better than one found in many.
    weight = {
        term: math.log((1 + len(indexed)) / (1 + sum(term in title | body for _, title, body in indexed))) + 1
        for term in query
    }
    best_passage = None
    best_score = 0.0
    for passage, title, body in indexed:
        matched = query & (title | body)
        if len(matched) * 2 <= len(query):
            continue
        score = sum(2 * weight[term] for term in query & title) + sum(weight[term] for term in query & body)
        if score > best_score:
            best_passage, best_score = passage, score
    return best_passage
