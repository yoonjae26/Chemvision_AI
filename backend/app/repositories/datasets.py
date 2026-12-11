"""Read-only repositories over the curated, versioned JSON datasets in /datasets.

Scientific reference data (elements, molecules, reactions, educational content) is
kept in version-controlled JSON files with provenance, loaded once into memory.
User-generated data lives in the relational database (see app/models).
"""
import json
import re
import unicodedata
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings


def _load(rel: str) -> dict:
    path: Path = get_settings().datasets_dir / rel
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def fold(text: str) -> str:
    """Lowercase and strip diacritics so 'Oxi', 'oxi' and 'Ôxi' match."""
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


_HANGUL = re.compile("[가-힣]")
KO_PARTICLES = "은는이가을를의과와에도로만"


def hangul_hit(kw: str, text: str) -> bool:
    """Korean keyword match. Multi-syllable keywords match as substrings (Korean compounds
    have no spaces); a one-syllable keyword must stand alone or be followed by one particle,
    so the acid keyword does not match a mountain name and an element name does not match a verb ending."""
    if len(kw) > 1:
        return kw in text
    return re.search(rf"(?<![가-힣]){re.escape(kw)}[{KO_PARTICLES}]?(?![가-힣])", text) is not None


class ElementRepository:
    def __init__(self, data: dict):
        self.source = data.get("source", {})
        self.elements: list[dict] = data["elements"]
        self.by_symbol = {e["symbol"]: e for e in self.elements}
        self.by_number = {e["atomic_number"]: e for e in self.elements}

    def mass(self, symbol: str) -> Decimal:
        return Decimal(str(self.by_symbol[symbol]["atomic_mass"]))

    def search(self, q: str) -> list[dict]:
        q = q.strip()
        if not q:
            return self.elements
        if q.isdigit():
            e = self.by_number.get(int(q))
            return [e] if e else []
        fq = fold(q)
        exact = [e for e in self.elements if e["symbol"].lower() == q.lower()]
        rest = [e for e in self.elements if e not in exact and any(fq in fold(n) for n in e["name"].values())]
        return exact + rest

    def categories(self) -> list[str]:
        seen: list[str] = []
        for e in self.elements:
            if e["category"] not in seen:
                seen.append(e["category"])
        return seen


class MoleculeRepository:
    def __init__(self, data: dict):
        self.molecules: list[dict] = data["molecules"]
        self.by_id = {m["id"]: m for m in self.molecules}

    def search(self, q: str) -> list[dict]:
        fq = fold(q.strip())
        if not fq:
            return self.molecules
        return [m for m in self.molecules
                if fq in m["formula"].lower() or fq == m["id"] or any(fq in fold(n) for n in m["name"].values())]

    def name_index(self) -> dict[str, str]:
        """folded common name (any language) -> formula; used by the AI intent parser."""
        idx = {}
        for m in self.molecules:
            for n in m["name"].values():
                idx[fold(n)] = m["formula"]
        return idx


class ReactionRepository:
    def __init__(self, data: dict):
        self.reactions: list[dict] = data["reactions"]
        self.by_id = {r["id"]: r for r in self.reactions}


class KnowledgeRepository:
    def __init__(self, kb: dict, bank: dict):
        self.topics: list[dict] = kb["topics"]
        self.by_id = {t["id"]: t for t in self.topics}
        self.source_note = kb.get("source_note", "")
        self.questions: list[dict] = bank["questions"]

    def retrieve(self, text: str, language: str, k: int = 2) -> list[dict]:
        """Lexical retrieval over curated topics (keywords in all languages,
        weighted towards the query language). Deterministic and explainable;
        can be swapped for an embedding store (ChromaDB/pgvector) later."""
        ft = fold(text)
        nfc = unicodedata.normalize("NFC", text.lower())
        scored = []
        for t in self.topics:
            score = 0.0
            for lang, words in t.get("keywords", {}).items():
                w = 1.0 if lang == language else 0.6
                for kw in words:
                    if _HANGUL.search(kw):  # compare Korean as NFC syllables (fold() would split them into jamo)
                        hit = hangul_hit(unicodedata.normalize("NFC", kw.lower()), nfc)
                        fk = kw
                    else:
                        fk = fold(kw)
                        if len(fk) < 2:
                            continue  # single letters ("a", "m") match everything
                        hit = re.search(rf"(?<![a-z0-9]){re.escape(fk)}(?![a-z0-9])", ft) is not None
                    if hit:
                        score += w * (1 + len(fk) / 10)
            if fold(t["content"].get(language, t["content"]["en"])["title"]) in ft:
                score += 3
            if score > 0:
                scored.append((score, t))
        scored.sort(key=lambda s: -s[0])
        return [t for _, t in scored[:k]]

    def questions_for(self, topic: str | None = None, level: str | None = None) -> list[dict]:
        qs = self.questions
        if topic:
            qs = [q for q in qs if q["topic"] == topic]
        if level:
            same = [q for q in qs if q["level"] == level]
            qs = same or qs
        return qs


@lru_cache
def elements() -> ElementRepository:
    return ElementRepository(_load("elements/elements.json"))


@lru_cache
def molecules() -> MoleculeRepository:
    return MoleculeRepository(_load("molecules/molecules.json"))


@lru_cache
def reactions() -> ReactionRepository:
    return ReactionRepository(_load("reactions/reactions.json"))


@lru_cache
def knowledge() -> KnowledgeRepository:
    return KnowledgeRepository(_load("educational_content/knowledge_base.json"),
                               _load("educational_content/question_bank.json"))
