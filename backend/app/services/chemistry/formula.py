"""Molecular formula parser.

Grammar (whitespace ignored):
    formula  := part (SEP part)*            SEP is '·', '•', '.', or '*' (hydrates)
    part     := [coefficient] group
    group    := unit+
    unit     := Element [count] | '(' group ')' [count] | '[' group ']' [count]

Supports simple formulas (H2O), parentheses (Ca(OH)2), nesting (K4[Fe(CN)6]),
and hydrates (CuSO4·5H2O). Ionic charges and isotopes are not supported and are
rejected with a clear error instead of being guessed.
"""
from collections import OrderedDict
from dataclasses import dataclass, field

from app.repositories.datasets import elements
from app.services.chemistry.errors import ChemistryError

_SUBSCRIPTS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SEPARATORS = "·•.*"
_MAX_LEN = 100


@dataclass
class ParsedFormula:
    formula: str
    elements: "OrderedDict[str, int]" = field(default_factory=OrderedDict)

    @property
    def hill(self) -> str:
        """Hill notation: C first, then H, then alphabetical (alphabetical if no C)."""
        keys = list(self.elements)
        if "C" in keys:
            order = ["C"] + (["H"] if "H" in keys else []) + sorted(k for k in keys if k not in ("C", "H"))
        else:
            order = sorted(keys)
        return "".join(f"{k}{self.elements[k] if self.elements[k] > 1 else ''}" for k in order)

    @property
    def atom_count(self) -> int:
        return sum(self.elements.values())

    def to_dict(self) -> dict:
        return {"formula": self.formula, "elements": dict(self.elements), "hill_formula": self.hill,
                "atom_count": self.atom_count}


class _Parser:
    def __init__(self, text: str):
        self.s = text
        self.i = 0
        self.known = elements().by_symbol

    def error(self, code: str, msg: str) -> ChemistryError:
        return ChemistryError(code, msg, formula=self.s, position=self.i)

    def peek(self) -> str:
        return self.s[self.i] if self.i < len(self.s) else ""

    def number(self) -> int | None:
        start = self.i
        while self.peek().isdigit():
            self.i += 1
        if start == self.i:
            return None
        n = int(self.s[start:self.i])
        if n == 0:
            raise self.error("zero_count", "Atom counts and coefficients must be at least 1.")
        if n > 10000:
            raise self.error("count_too_large", "Count is too large.")
        return n

    def group(self, closing: str | None) -> dict[str, int]:
        counts: dict[str, int] = OrderedDict()
        while True:
            c = self.peek()
            if c == "" or c in _SEPARATORS:
                if closing:
                    raise self.error("unbalanced_parentheses", f"Missing closing '{closing}'.")
                break
            if c in ")]":
                if c != closing:
                    raise self.error("unbalanced_parentheses", f"Unexpected '{c}'.")
                break
            if c in "([":
                self.i += 1
                inner = self.group(")" if c == "(" else "]")
                self.i += 1  # consume closer
                if not inner:
                    raise self.error("empty_group", "Empty parentheses are not allowed.")
                mult = self.number() or 1
                for el, n in inner.items():
                    counts[el] = counts.get(el, 0) + n * mult
                continue
            if c.isupper():
                sym = c
                self.i += 1
                if self.peek().islower():
                    two = sym + self.peek()
                    if two in self.known:
                        sym = two
                        self.i += 1
                    elif sym not in self.known:
                        raise self.error("unknown_element", f"Unknown element symbol '{two}'.")
                if sym not in self.known:
                    raise self.error("unknown_element", f"Unknown element symbol '{sym}'.")
                if self.peek().islower():
                    raise self.error("unknown_element", f"Unknown element symbol '{sym}{self.peek()}'.")
                n = self.number() or 1
                counts[sym] = counts.get(sym, 0) + n
                continue
            if c in "+-^":
                raise self.error("charges_not_supported", "Ionic charges are not supported in formulas.")
            if c.islower():
                raise self.error("lowercase_symbol", f"Element symbols must start with a capital letter (found '{c}').")
            raise self.error("invalid_character", f"Invalid character '{c}'.")
        return counts

    def parse(self) -> dict[str, int]:
        total: dict[str, int] = OrderedDict()
        while True:
            coef = self.number() or 1
            part = self.group(None)
            if not part:
                raise self.error("empty_formula", "Formula part is empty.")
            for el, n in part.items():
                total[el] = total.get(el, 0) + n * coef
            if self.peek() in _SEPARATORS and self.peek():
                self.i += 1
                continue
            break
        return total


def normalize(text: str) -> str:
    return "".join(text.translate(_SUBSCRIPTS).split())


def parse_formula(text: str) -> ParsedFormula:
    if text is None:
        raise ChemistryError("empty_formula", "Formula is empty.")
    s = normalize(text)
    if not s:
        raise ChemistryError("empty_formula", "Formula is empty.")
    if len(s) > _MAX_LEN:
        raise ChemistryError("formula_too_long", f"Formula longer than {_MAX_LEN} characters.")
    if not (s[0].isupper() or s[0].isdigit() or s[0] in "(["):
        raise ChemistryError("lowercase_symbol", "Formula must start with an element symbol.", formula=s)
    counts = _Parser(s).parse()
    return ParsedFormula(formula=s, elements=OrderedDict(counts))
