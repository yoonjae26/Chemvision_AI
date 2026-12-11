"""Request/response schemas for the AI Presentation Generator (spec §9.1, §10.9, §13)."""
from typing import Literal

from pydantic import BaseModel, Field

from presentation_service.schema import Outline, Slide


class PresentationConfig(BaseModel):
    topic: str = Field(min_length=2, max_length=120)
    subject: str = "Chemistry"
    education_level: Literal["middle_school", "high_school", "university"] = "high_school"
    grade: str | None = Field(default=None, max_length=40)
    language: Literal["ko", "vi", "en"] = "en"
    duration_minutes: int = Field(default=45, ge=10, le=180)
    difficulty: Literal["easy", "medium", "hard", "mixed"] = "mixed"
    teaching_style: Literal["lecture", "inquiry", "socratic"] = "lecture"
    objectives: list[str] = Field(default_factory=list, max_length=5)
    slide_count: int = Field(default=12, ge=5, le=30)
    quiz_questions: int = Field(default=3, ge=0, le=10)
    theme: Literal["modern_science", "academic_classroom", "dark_laboratory"] = "modern_science"
    include_examples: bool = True
    include_molecular_diagrams: bool = True
    include_equations: bool = True
    include_practice: bool = True
    include_quiz: bool = True
    include_answer_key: bool = True


class GenerateRequest(PresentationConfig):
    outline: Outline | None = None  # the teacher-reviewed outline; planned automatically when omitted


class SlidePatch(BaseModel):
    title: str | None = None
    subtitle: str | None = None
    body: str | None = None
    bullet_points: list[str] | None = None
    formula: str | None = None
    speaker_notes: str | None = None


class SlideCreate(BaseModel):
    position: int = Field(ge=1)
    slide: Slide


class ReorderRequest(BaseModel):
    slide_ids: list[str]


class RegenerateSlideRequest(BaseModel):
    slide_id: str


class PresentationPatch(BaseModel):
    title: str | None = Field(default=None, max_length=70)
    theme: Literal["modern_science", "academic_classroom", "dark_laboratory"] | None = None
