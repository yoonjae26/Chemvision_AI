"""Strict slide-deck schema (spec §10.4–10.5).

The LLM (or the offline planner) only ever produces data matching these models.
No PowerPoint instructions or code are accepted: the renderer decides layout.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SlideType = Literal["title", "learning_objectives", "concept", "formula", "molecular_structure", "reaction",
                    "comparison", "diagram", "example", "exercise", "quiz", "summary", "references"]
ThemeName = Literal["modern_science", "academic_classroom", "dark_laboratory"]
Language = Literal["ko", "vi", "en"]
Level = Literal["middle_school", "high_school", "university"]

# Visible-text limits that keep every approved template free of overflow.
MAX_TITLE = 70
MAX_BULLETS = 6
MAX_BULLET = 120
MAX_BODY = 420


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Visual(Strict):
    type: Literal["molecule_2d", "atom_diagram", "reaction_diagram", "comparison_table", "none"] = "none"
    asset_id: str | None = None  # molecule id (molecule_2d) or element symbol (atom_diagram)


class Comparison(Strict):
    headers: list[str] = Field(min_length=2, max_length=4)
    rows: list[list[str]] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def _shape(self):
        for r in self.rows:
            if len(r) != len(self.headers):
                raise ValueError("every comparison row needs one cell per header")
            if any(len(c) > 60 for c in r):
                raise ValueError("comparison cells must be ≤ 60 characters")
        return self


class WorkedExample(Strict):
    problem: str = Field(max_length=240)
    steps: list[str] = Field(min_length=1, max_length=5)
    answer: str = Field(max_length=120)
    engine_verified: bool = False  # true only when numbers came from the Chemistry Engine


class QuizItem(Strict):
    question: str = Field(max_length=220)
    options: list[str] = Field(min_length=2, max_length=4)
    answer_index: int
    explanation: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def _idx(self):
        if not 0 <= self.answer_index < len(self.options):
            raise ValueError("answer_index out of range")
        return self


class Reference(Strict):
    source_id: str
    title: str
    url: str | None = None
    license: str | None = None


class Slide(Strict):
    slide_number: int = Field(ge=1)
    type: SlideType
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    subtitle: str | None = Field(default=None, max_length=140)
    bullet_points: list[str] = Field(default_factory=list, max_length=MAX_BULLETS)
    body: str | None = Field(default=None, max_length=MAX_BODY)
    formula: str | None = Field(default=None, max_length=80)      # e.g. "n = m / M"
    equation: str | None = Field(default=None, max_length=120)    # e.g. "2H2 + O2 -> 2H2O" (engine-validated)
    comparison: Comparison | None = None
    example: WorkedExample | None = None
    quiz: list[QuizItem] = Field(default_factory=list, max_length=3)
    references: list[Reference] = Field(default_factory=list, max_length=8)
    visual: Visual = Field(default_factory=Visual)
    speaker_notes: str = Field(default="", max_length=3000)

    @field_validator("bullet_points")
    @classmethod
    def _bullets(cls, v):
        for b in v:
            if len(b) > MAX_BULLET:
                raise ValueError(f"bullet longer than {MAX_BULLET} characters")
        return v

    @model_validator(mode="after")
    def _required_parts(self):
        t = self.type
        if t == "comparison" and not self.comparison:
            raise ValueError("comparison slide needs `comparison`")
        if t == "example" and not self.example:
            raise ValueError("example slide needs `example`")
        if t == "quiz" and not self.quiz:
            raise ValueError("quiz slide needs `quiz` items")
        if t == "reaction" and not self.equation:
            raise ValueError("reaction slide needs `equation`")
        if t == "formula" and not self.formula:
            raise ValueError("formula slide needs `formula`")
        if t == "molecular_structure" and not (self.visual.type == "molecule_2d" and self.visual.asset_id):
            raise ValueError("molecular_structure slide needs a molecule_2d visual with asset_id")
        if t == "references" and not self.references:
            raise ValueError("references slide needs `references`")
        return self


class Presentation(Strict):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    subject: str = "Chemistry"
    topic_id: str | None = None
    language: Language
    education_level: Level
    grade: str | None = None
    duration_minutes: int = Field(ge=5, le=240)
    theme: ThemeName = "modern_science"
    slides: list[Slide] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def _numbering(self):
        for i, s in enumerate(self.slides, 1):
            s.slide_number = i  # numbering is always rewritten, never trusted
        return self


class OutlineItem(Strict):
    type: SlideType
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    focus: str | None = Field(default=None, max_length=120)  # e.g. a molecule id, reaction id or sub-topic


class Outline(Strict):
    title: str = Field(max_length=MAX_TITLE)
    topic_id: str
    language: Language
    education_level: Level
    duration_minutes: int
    objectives: list[str] = Field(default_factory=list, max_length=5)
    items: list[OutlineItem] = Field(min_length=3, max_length=40)
