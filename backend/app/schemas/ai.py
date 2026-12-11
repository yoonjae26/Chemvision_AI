from typing import Literal

from pydantic import BaseModel, Field, field_validator

Language = Literal["ko", "vi", "en"]
Level = Literal["middle_school", "high_school", "university"]
SIMULATIONS = ("periodic_table", "atom_viewer", "molecule_viewer", "mole_simulation", "mole_calculator",
               "reaction_explorer")


class TutorAnswer(BaseModel):
    """Structured tutor output (PRD §9.4 output structure)."""
    short_explanation: str = Field(min_length=1, max_length=3000)
    scientific_concept: str = Field(default="", max_length=3000)
    example: str = Field(default="", max_length=2000)
    formula: str = Field(default="", max_length=300)
    steps: list[str] = Field(default_factory=list, max_length=20)
    common_misunderstanding: str = Field(default="", max_length=1500)
    follow_up_question: str = Field(default="", max_length=600)
    analogies: list[str] = Field(default_factory=list, max_length=5)
    uncertainty: str | None = None
    related_topics: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("formula", "example", "scientific_concept", "common_misunderstanding",
                     "follow_up_question", mode="before")
    @classmethod
    def none_to_empty(cls, v):
        return "" if v is None else v


class TutorRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Language = "en"
    educational_level: Level = "high_school"
    conversation_id: str | None = None
    context: dict = Field(default_factory=dict)


class ConceptItem(BaseModel):
    title: str
    explanation: str


class VisualizationItem(BaseModel):
    simulation: str
    purpose: str = ""
    parameters: dict = Field(default_factory=dict)


class ActivityItem(BaseModel):
    title: str
    description: str = ""
    duration_minutes: int = Field(default=5, ge=0, le=180)


class MCQ(BaseModel):
    question: str
    options: list[str] = Field(min_length=2, max_length=6)
    answer_index: int = Field(ge=0)
    explanation: str = ""
    difficulty: str = "medium"
    misconception_tag: str = ""
    topic: str = ""
    kind: str = "concept"  # concept | calculation

    @field_validator("answer_index")
    @classmethod
    def in_range(cls, v, info):
        opts = info.data.get("options") or []
        if opts and v >= len(opts):
            raise ValueError("answer_index out of range")
        return v


class LessonContent(BaseModel):
    lesson_title: str = Field(min_length=1)
    learning_objectives: list[str] = Field(min_length=1)
    prerequisite_knowledge: list[str] = Field(default_factory=list)
    introduction: str = ""
    core_concepts: list[ConceptItem] = Field(default_factory=list)
    scientific_explanations: list[str] = Field(default_factory=list)
    visualizations: list[VisualizationItem] = Field(default_factory=list)
    interactive_activities: list[ActivityItem] = Field(default_factory=list)
    assessment_questions: list[MCQ] = Field(default_factory=list)
    answer_key: list[str] = Field(default_factory=list)
    misconceptions: list[str] = Field(default_factory=list)
    teacher_notes: str = ""

    @field_validator("visualizations")
    @classmethod
    def only_supported(cls, v):
        # Never recommend simulations ChemVision does not have.
        return [x for x in v if x.simulation in SIMULATIONS]


class LessonRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=200)
    educational_level: Level = "high_school"
    language: Language = "en"
    duration_minutes: int = Field(default=45, ge=10, le=240)
    learning_objectives: list[str] = Field(default_factory=list, max_length=10)


class LessonUpdate(BaseModel):
    content: LessonContent | None = None
    status: Literal["draft", "published", "archived"] | None = None


class QuizList(BaseModel):
    questions: list[MCQ] = Field(min_length=1)


class QuizRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=200)
    educational_level: Level = "high_school"
    language: Language = "en"
    difficulty: Literal["easy", "medium", "hard", "mixed"] = "mixed"
    question_count: int = Field(default=6, ge=1, le=20)
    calculation_count: int = Field(default=2, ge=0, le=10)
    title: str | None = None


class QuizUpdate(BaseModel):
    title: str | None = None
    questions: list[MCQ] | None = None
