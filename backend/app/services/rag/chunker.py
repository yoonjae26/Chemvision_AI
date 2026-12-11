"""Chemistry-aware semantic chunking (spec §7.3–7.4).

Rules:
  * split at headings first (they become `section_title` and parent chunks),
  * then at paragraph boundaries, packing paragraphs up to ~target characters,
  * a line that holds an equation / formula / table row is an atomic unit and is
    never split (and is kept together with the sentence that introduces it),
  * oversized paragraphs are split at sentence boundaries only.
"""
import re
from dataclasses import dataclass, field

HEADING = re.compile(r"^(#{1,4}\s+.+|(\d+(\.\d+)*)\s+[A-Z가-힣À-Ỹ].{2,80}|[A-Z][A-Z0-9 ,:&-]{4,80})$")
EQUATION = re.compile(r"(->|→|⟶|⇌|=)")
FORMULA_TOKEN = re.compile(r"\b\d*(?:[A-Z][a-z]?\d+)+(?:[A-Z][a-z]?\d*)*\b")
TABLE_ROW = re.compile(r"(\|.*\|)|(\t.*\t)|(^(\S+\s{2,}){2,}\S+$)")
SENT = re.compile(r"(?<=[.!?。])\s+(?=[A-Z가-힣À-Ỹ0-9])")


@dataclass
class Chunk:
    content: str
    section_title: str = ""
    page_number: int | None = None
    parent_index: int | None = None
    meta: dict = field(default_factory=dict)


def is_atomic(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if TABLE_ROW.search(s):
        return True
    return bool(EQUATION.search(s) and FORMULA_TOKEN.search(s)) and len(s) < 240


def _blocks(text: str) -> list[str]:
    """Paragraph blocks; consecutive atomic lines (equation sets, tables) stay one block
    and are glued to the preceding paragraph."""
    lines = text.replace("\r", "").split("\n")
    blocks: list[str] = []
    buf: list[str] = []
    atomic_run = False
    for ln in lines:
        if not ln.strip():
            if buf and not atomic_run:
                blocks.append("\n".join(buf))
                buf = []
            continue
        if is_atomic(ln):
            atomic_run = True
            buf.append(ln.rstrip())
            continue
        if atomic_run and buf:
            blocks.append("\n".join(buf))
            buf = []
        atomic_run = False
        buf.append(ln.strip())
    if buf:
        blocks.append("\n".join(buf))
    # glue an equation/table block to the paragraph that introduces it
    out: list[str] = []
    for b in blocks:
        if out and all(is_atomic(x) for x in b.split("\n")):
            out[-1] = out[-1] + "\n" + b
        else:
            out.append(b)
    return out


def _split_long(block: str, target: int) -> list[str]:
    if len(block) <= target * 1.5 or any(is_atomic(x) for x in block.split("\n")):
        return [block]
    parts, cur = [], ""
    for s in SENT.split(block):
        if len(cur) + len(s) > target and cur:
            parts.append(cur.strip())
            cur = ""
        cur += s + " "
    if cur.strip():
        parts.append(cur.strip())
    return parts


def chunk_text(text: str, page_number: int | None = None, target: int = 900, section: str = "") -> list[Chunk]:
    chunks: list[Chunk] = []
    current_section = section
    pending = ""
    for raw in _blocks(text):
        first, _, rest = raw.partition("\n")
        first = first.strip()
        if HEADING.match(first) and len(first) < 100 and not is_atomic(first):
            if pending.strip():
                chunks.append(Chunk(pending.strip(), current_section, page_number))
                pending = ""
            current_section = first.lstrip("# ").strip()
            raw = rest.strip("\n")  # a heading directly above its paragraph: keep the paragraph
            if not raw.strip():
                continue
        for piece in _split_long(raw, target):
            if len(pending) + len(piece) > target and pending:
                chunks.append(Chunk(pending.strip(), current_section, page_number))
                pending = ""
            pending += piece + "\n\n"
    if pending.strip():
        chunks.append(Chunk(pending.strip(), current_section, page_number))
    return chunks


def never_splits_equations(chunks: list[Chunk], text: str) -> bool:
    """Property used in tests: every atomic line of the source appears intact in one chunk."""
    atomic = [ln.strip() for ln in text.split("\n") if is_atomic(ln)]
    return all(any(a in c.content for c in chunks) for a in atomic)
