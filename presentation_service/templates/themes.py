"""PowerPoint themes (spec §10.7). Colours are RGB hex; fonts cover ko/vi/en:
Latin text (incl. Vietnamese diacritics) uses the latin face, Hangul uses the
East-Asian face, which PowerPoint and LibreOffice both honour."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    name: str
    label: str
    background: str
    surface: str          # cards / boxes
    surface_line: str
    title: str
    text: str
    muted: str
    accent: str
    accent2: str
    good: str
    on_accent: str
    latin_font: str
    ea_font: str
    title_size: int = 34
    body_size: int = 20


THEMES: dict[str, Theme] = {
    "modern_science": Theme(
        name="modern_science", label="Modern Science",
        background="FFFFFF", surface="F1F7FB", surface_line="CFE3EE", title="0B2545", text="1F2937",
        muted="64748B", accent="0284C7", accent2="06B6D4", good="047857", on_accent="FFFFFF",
        latin_font="Arial", ea_font="Malgun Gothic"),
    "academic_classroom": Theme(
        name="academic_classroom", label="Academic Classroom",
        background="FBFAF6", surface="FFFFFF", surface_line="D6D3C9", title="1E1B4B", text="1C1917",
        muted="57534E", accent="7C2D12", accent2="B45309", good="166534", on_accent="FFFFFF",
        latin_font="Cambria", ea_font="Batang", title_size=32),
    "dark_laboratory": Theme(
        name="dark_laboratory", label="Dark Laboratory",
        background="0A1428", surface="12213F", surface_line="26406E", title="FFFFFF", text="E2E8F0",
        muted="94A3B8", accent="22D3EE", accent2="A78BFA", good="34D399", on_accent="050B1A",
        latin_font="Arial", ea_font="Malgun Gothic"),
}


def get_theme(name: str) -> Theme:
    return THEMES.get(name, THEMES["modern_science"])
