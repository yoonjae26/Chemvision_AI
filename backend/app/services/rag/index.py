"""Hybrid multilingual retrieval (spec §7.1, §7.5).

  sparse  BM25 over a multilingual tokenizer (Hangul character bigrams, Vietnamese
          syllables with and without diacritics, English words, chemical formulas)
  dense   BGE-M3 embeddings (1024-d, multilingual) when RAG_EMBEDDINGS_ENABLED=true and
          the model is available locally — stored per chunk; pgvector on PostgreSQL
  fusion  Reciprocal Rank Fusion, + same-language and concept boosts
  rerank  BGE cross-encoder when RAG_RERANKER_ENABLED=true
If the best evidence is weak, search() returns no evidence and `reliable=False`,
so the caller communicates uncertainty instead of citing something irrelevant.
"""
import logging
import math
import re
import threading
import unicodedata
from collections import Counter
from functools import lru_cache

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import RAGChunk, RAGDocument

log = logging.getLogger("chemvision.rag")
_HANGUL = re.compile(r"[가-힣]+")
_WORD = re.compile(r"[0-9A-Za-zÀ-ỹĐđ]+")
_FORMULA = re.compile(r"\b\d*(?:[A-Z][a-z]?\d*){1,8}\b")
STOP = {"the", "a", "an", "of", "and", "or", "is", "are", "in", "to", "what", "how", "why", "for", "on", "with", "be",
        "la", "và", "của", "có", "các", "những", "là", "gì", "thế", "nào", "trong", "một", "cho", "được", "không"}


def fold(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text or "")
    text = text.translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))
    out: list[str] = []
    for f in _FORMULA.findall(text):
        if re.search(r"[A-Z]", f) and (re.search(r"\d", f) or len(f) <= 2):
            out.append("f:" + f.lower())
    for h in _HANGUL.findall(text):
        out.extend(h[i:i + 2] for i in range(len(h) - 1)) if len(h) > 1 else out.append(h)
    for w in _WORD.findall(text):
        lw = w.lower()
        if lw in STOP or len(lw) == 1 and not lw.isdigit():
            continue
        out.append(lw)
        fw = fold(lw)
        if fw != lw:
            out.append(fw)
    return out


FILLER = {"please", "explain", "tell", "me", "about", "can", "you", "could", "help", "understand", "give", "does",
          "do", "mean", "simple", "words", "who", "when", "where", "which", "i", "my", "we", "it", "this", "that",
          "giải", "giai", "thích", "thich", "giúp", "giup", "mình", "minh", "hiểu", "hieu", "bạn", "ban", "về", "ve",
          "nói", "noi", "đơn", "don", "giản", "gian", "nghĩa", "nghia", "cho", "biết", "biet", "hãy", "hay"}


KO_ENDINGS = re.compile("(이란|에서|으로|에게|이는|하는|은|는|이|가|을|를|의|과|와|에|도|로|란)$")


def _query_words(text: str) -> list[set[str]]:
    """Content words of a query, each as the set of index tokens it produces."""
    out = []
    for w in re.split(r"\s+", unicodedata.normalize("NFC", text or "")):
        w = w.strip("?.,!;:()[]'\"“”")
        if not w or w.lower() in FILLER:
            continue
        if _HANGUL.fullmatch(w) and len(w) > 1:  # drop one trailing particle: 높이는 → 높이, 결합이란 → 결합
            w = re.sub(KO_ENDINGS, "", w) or w
        toks = tokens(w)
        # surface forms only: the diacritic-free copy of "đô" is "do", which would match English text
        surface = [t for t in toks if not (fold(t) == t and any(o != t and fold(o) == t for o in toks))]
        if surface:
            out.append(set(surface))
    return out


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.4, b: float = 0.72):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        self.avg = sum(self.len) / max(len(docs), 1)
        df = Counter(t for d in self.tf for t in d)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def scores(self, q: list[str]) -> list[float]:
        out = []
        for tf, ln in zip(self.tf, self.len):
            s = 0.0
            for t in q:
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            out.append(s)
        return out


@lru_cache(maxsize=1)
def _embedder():
    s = get_settings()
    if not s.rag_embeddings_enabled:
        return None
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(s.rag_embedding_model)
    except Exception as e:  # noqa: BLE001 — model missing → sparse-only retrieval
        log.warning("dense retrieval disabled: %s", e)
        return None


@lru_cache(maxsize=1)
def _reranker():
    s = get_settings()
    if not s.rag_reranker_enabled:
        return None
    try:
        from sentence_transformers import CrossEncoder
        return CrossEncoder(s.rag_reranker_model)
    except Exception as e:  # noqa: BLE001
        log.warning("reranker disabled: %s", e)
        return None


def embed(texts: list[str]) -> list[list[float]] | None:
    m = _embedder()
    if m is None:
        return None
    return [list(map(float, v)) for v in m.encode(texts, normalize_embeddings=True, batch_size=16)]


class Index:
    def __init__(self):
        self.lock = threading.Lock()
        self.version = -1
        self.chunks: list[dict] = []
        self.bm25: BM25 | None = None
        self.vectors: list[list[float] | None] = []

    def build(self, db=None):
        own = db is None
        db = db or SessionLocal()
        try:
            rows = db.execute(select(RAGChunk, RAGDocument.title).join(RAGDocument)
                              .where(RAGDocument.status == "indexed")).all()
            self.chunks = [{"chunk_id": c.id, "document_id": c.document_id, "title": t, "content": c.content,
                            "page_number": c.page_number, "section_title": c.section_title, "language": c.language,
                            "concept_id": c.concept_id, "source_url": c.source_url, "source_license": c.source_license,
                            "education_level": c.education_level, "document_version": c.document_version}
                           for c, t in rows]
            self.vectors = [c.embedding for c, _ in rows]
            self.bm25 = BM25([tokens(f"{c['title']} {c['section_title']} {c['content']}") for c in self.chunks])
        finally:
            if own:
                db.close()

    def coverage(self, query: str, i: int) -> float:
        """Share of the query's content words found in chunk i.  Words, not tokens: a
        Vietnamese word counts once (with or without diacritics) and a Korean word counts
        as found when any of its bigrams is found."""
        tf = self.bm25.tf[i]
        words = _query_words(query)
        if not words:
            return 0.0
        # a word is found when at least half of its tokens are (Korean compounds: 에베레스트산 ≠ 아세트산)
        return sum(sum(t in tf for t in w) / len(w) >= 0.5 for w in words) / len(words)

    def search(self, query: str, language: str | None = None, k: int = 4, concept_ids: list[str] | None = None,
               min_score: float = 2.0) -> dict:
        with self.lock:
            if self.bm25 is None or _dirty["v"] != self.version:
                self.build()
                self.version = _dirty["v"]
        if not self.chunks:
            return {"reliable": False, "evidence": [], "method": "empty_index"}
        q = tokens(query)
        sparse = self.bm25.scores(q)
        order_s = sorted(range(len(sparse)), key=lambda i: -sparse[i])[:50]
        fused: dict[int, float] = {}
        for r, i in enumerate(order_s):
            if sparse[i] > 0:
                fused[i] = fused.get(i, 0) + 1 / (60 + r)
        method = "bm25"
        qv = embed([query])
        dense = None
        if qv and any(self.vectors):
            v = qv[0]
            dense = [sum(a * b for a, b in zip(v, e)) if e else -1 for e in self.vectors]
            for r, i in enumerate(sorted(range(len(dense)), key=lambda i: -dense[i])[:50]):
                fused[i] = fused.get(i, 0) + 1 / (60 + r)
            method = "hybrid(bm25+bge-m3)"
        for i in list(fused):
            c = self.chunks[i]
            if language and c["language"] == language:
                fused[i] += 0.004
            if concept_ids and c["concept_id"] in concept_ids:
                fused[i] += 0.006
        cand = sorted(fused, key=lambda i: -fused[i])[: max(k * 4, 12)]
        rr = _reranker()
        if rr and cand:
            sc = rr.predict([(query, self.chunks[i]["content"]) for i in cand])
            cand = [i for _, i in sorted(zip(sc, cand), key=lambda x: -x[0])]
            method += "+rerank"
        top_sparse = max((sparse[i] for i in cand), default=0)
        top_dense = max((dense[i] for i in cand), default=0) if dense else 0
        cover = max((self.coverage(query, i) for i in cand[:k]), default=0)
        # one shared common word ("match", "pháp") is not evidence: require that a good part of
        # the query's content words occur in the passage, or a strong dense similarity
        reliable = (top_sparse >= min_score and cover >= 0.5) or top_dense >= 0.55
        ev = []
        seen_docs: Counter = Counter()
        for i in cand:
            c = self.chunks[i]
            if seen_docs[c["document_id"]] >= 2:
                continue
            seen_docs[c["document_id"]] += 1
            ev.append({**c, "score": round(fused[i], 5), "bm25": round(sparse[i], 3)})
            if len(ev) == k:
                break
        for n, e in enumerate(ev, 1):
            e["citation"] = f"S{n}"
        return {"reliable": reliable, "evidence": ev if reliable else [], "method": method,
                "candidates_considered": len(fused)}


_dirty = {"v": 0}
INDEX = Index()


def invalidate():
    _dirty["v"] += 1


def search(query: str, language: str | None = None, k: int = 4, concept_ids: list[str] | None = None) -> dict:
    return INDEX.search(query, language, k, concept_ids)
