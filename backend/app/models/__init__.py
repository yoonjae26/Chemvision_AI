"""Relational schema (PRD §10). UUID primary keys, foreign keys, indexes on lookup
fields, JSON columns for flexible educational metadata (JSONB on PostgreSQL).

Scientific reference data (elements/molecules/reactions) is served from the
versioned datasets in /datasets; the `chemical_reactions` table is not needed for
the MVP and is omitted on purpose (see docs/ARCHITECTURE.md).
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def uid() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------- identity & organizations ----------

class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20), index=True)  # student | teacher | institution_admin
    preferred_language: Mapped[str] = mapped_column(String(5), default="en")
    educational_level: Mapped[str] = mapped_column(String(20), default="high_school")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120))
    organization_type: Mapped[str] = mapped_column(String(30), default="school")
    subscription_plan: Mapped[str] = mapped_column(String(30), default="free")
    join_code: Mapped[str] = mapped_column(String(12), unique=True, index=True)


class OrganizationMember(Base):
    __tablename__ = "organization_members"
    __table_args__ = (UniqueConstraint("organization_id", "user_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Classroom(TimestampMixin, Base):
    __tablename__ = "classrooms"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    organization_id: Mapped[str | None] = mapped_column(ForeignKey("organizations.id", ondelete="SET NULL"), index=True, nullable=True)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    educational_level: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(60), default="chemistry")
    join_code: Mapped[str] = mapped_column(String(12), unique=True, index=True)


class ClassroomMember(Base):
    __tablename__ = "classroom_members"
    __table_args__ = (UniqueConstraint("classroom_id", "student_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    classroom_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------- chemistry ----------

class ChemistryCalculationLog(TimestampMixin, Base):
    __tablename__ = "chemistry_calculation_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    calculation_type: Mapped[str] = mapped_column(String(40), index=True)
    input_json: Mapped[dict] = mapped_column(JSONType)
    output_json: Mapped[dict] = mapped_column(JSONType)


# ---------- AI ----------

class AIConversation(TimestampMixin, Base):
    __tablename__ = "ai_conversations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    conversation_type: Mapped[str] = mapped_column(String(30), default="tutor")
    language: Mapped[str] = mapped_column(String(5))
    educational_level: Mapped[str] = mapped_column(String(20))


class AIMessage(TimestampMixin, Base):
    __tablename__ = "ai_messages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("ai_conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(12))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    model: Mapped[str | None] = mapped_column(String(60), nullable=True)
    token_usage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AIGeneratedLesson(TimestampMixin, Base):
    __tablename__ = "ai_generated_lessons"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    topic: Mapped[str] = mapped_column(String(120))
    educational_level: Mapped[str] = mapped_column(String(20))
    language: Mapped[str] = mapped_column(String(5))
    content_json: Mapped[dict] = mapped_column(JSONType)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    model: Mapped[str | None] = mapped_column(String(60), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class AIGeneratedQuiz(TimestampMixin, Base):
    __tablename__ = "ai_generated_quizzes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    topic: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(200), default="")
    language: Mapped[str] = mapped_column(String(5), default="en")
    educational_level: Mapped[str] = mapped_column(String(20), default="high_school")
    questions_json: Mapped[list] = mapped_column(JSONType)
    answer_key_json: Mapped[list] = mapped_column(JSONType)
    model: Mapped[str | None] = mapped_column(String(60), nullable=True)


class AIPromptVersion(TimestampMixin, Base):
    __tablename__ = "ai_prompt_versions"
    __table_args__ = (UniqueConstraint("prompt_name", "version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    prompt_name: Mapped[str] = mapped_column(String(60), index=True)
    version: Mapped[str] = mapped_column(String(20))
    prompt_template: Mapped[str] = mapped_column(Text)


# ---------- learning management ----------

class Assignment(TimestampMixin, Base):
    __tablename__ = "assignments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    classroom_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    quiz_id: Mapped[str | None] = mapped_column(ForeignKey("ai_generated_quizzes.id", ondelete="SET NULL"), nullable=True)
    questions_json: Mapped[list] = mapped_column(JSONType, default=list)


class AssignmentSubmission(Base):
    __tablename__ = "assignment_submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "student_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    assignment_id: Mapped[str] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    answers_json: Mapped[list] = mapped_column(JSONType)
    score: Mapped[float] = mapped_column(Float)
    feedback_json: Mapped[list] = mapped_column(JSONType)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningProgress(Base):
    __tablename__ = "learning_progress"
    __table_args__ = (UniqueConstraint("student_id", "topic"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    topic: Mapped[str] = mapped_column(String(60), index=True)
    mastery_score: Mapped[float] = mapped_column(Float, default=0.0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    misconceptions_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    organization_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict)


# ---------- AI presentation generator (spec §12) ----------
# PPTX binaries live in private file storage (settings.storage_dir); the DB keeps paths only.

class Presentation(TimestampMixin, Base):
    __tablename__ = "presentations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    topic: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(5))
    education_level: Mapped[str] = mapped_column(String(20))
    duration_minutes: Mapped[int] = mapped_column(Integer, default=45)
    slide_count: Mapped[int] = mapped_column(Integer, default=0)
    theme: Mapped[str] = mapped_column(String(40), default="modern_science")
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)  # queued|running|completed|failed
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    config_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    outline_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    validation_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    current_version: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class PresentationSlide(TimestampMixin, Base):
    __tablename__ = "presentation_slides"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    presentation_id: Mapped[str] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    slide_number: Mapped[int] = mapped_column(Integer)
    slide_type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    content_json: Mapped[dict] = mapped_column(JSONType)
    speaker_notes: Mapped[str] = mapped_column(Text, default="")
    asset_ids: Mapped[list] = mapped_column(JSONType, default=list)
    outline_item_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class PresentationAsset(TimestampMixin, Base):
    __tablename__ = "presentation_assets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    presentation_id: Mapped[str] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    asset_type: Mapped[str] = mapped_column(String(40))
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_type: Mapped[str] = mapped_column(String(40))
    source_reference: Mapped[str] = mapped_column(String(500), default="")


class PresentationJob(Base):
    __tablename__ = "presentation_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    presentation_id: Mapped[str] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    job_type: Mapped[str] = mapped_column(String(30))  # generate | regenerate | render | regenerate_slide
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str] = mapped_column(String(60), default="")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PresentationVersion(TimestampMixin, Base):
    __tablename__ = "presentation_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    presentation_id: Mapped[str] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    version_number: Mapped[int] = mapped_column(Integer)
    file_path: Mapped[str] = mapped_column(String(500))
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    content_snapshot: Mapped[dict] = mapped_column(JSONType)
    validation_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    note: Mapped[str] = mapped_column(String(200), default="")
    __table_args__ = (UniqueConstraint("presentation_id", "version_number"),)


# ---------- private LLM: model registry, evaluations, feedback (spec §3.2, §6, §13) ----------

class LLMModelVersion(TimestampMixin, Base):
    __tablename__ = "llm_model_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120), unique=True)      # e.g. chemvision-qwen3-8b-sft-v1
    base_model: Mapped[str] = mapped_column(String(120))              # e.g. Qwen/Qwen3-8B
    base_revision: Mapped[str] = mapped_column(String(80), default="")
    adapter_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    adapter_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    dataset_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    training_config: Mapped[dict] = mapped_column(JSONType, default=dict)
    serving_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="candidate", index=True)  # candidate|active|retired
    notes: Mapped[str] = mapped_column(Text, default="")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    model_version_id: Mapped[str | None] = mapped_column(ForeignKey("llm_model_versions.id", ondelete="SET NULL"),
                                                         nullable=True, index=True)
    model_label: Mapped[str] = mapped_column(String(120))
    benchmark_version: Mapped[str] = mapped_column(String(40))
    config: Mapped[dict] = mapped_column(JSONType, default=dict)   # e.g. {"rag": true, "engine": true}
    status: Mapped[str] = mapped_column(String(20), default="queued")
    metrics: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    results_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIFeedback(TimestampMixin, Base):
    __tablename__ = "ai_feedback"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    message_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    rating: Mapped[int] = mapped_column(Integer)  # -1 | 1
    category: Mapped[str] = mapped_column(String(40), default="general")  # wrong_fact|wrong_calc|unclear|language|other
    comment: Mapped[str] = mapped_column(Text, default="")
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)


class RAGDocument(TimestampMixin, Base):
    __tablename__ = "rag_documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    title: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_license: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(5))
    education_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    document_version: Mapped[str] = mapped_column(String(40), default="1")
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="indexed")
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)


class RAGChunk(Base):
    __tablename__ = "rag_chunks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    document_id: Mapped[str] = mapped_column(ForeignKey("rag_documents.id", ondelete="CASCADE"), index=True)
    parent_chunk_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    concept_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    content: Mapped[str] = mapped_column(Text)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_title: Mapped[str] = mapped_column(String(300), default="")
    language: Mapped[str] = mapped_column(String(5), index=True)
    education_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_license: Mapped[str] = mapped_column(String(120))
    document_version: Mapped[str] = mapped_column(String(40), default="1")
    embedding: Mapped[list | None] = mapped_column(JSONType, nullable=True)  # pgvector column on PostgreSQL (see migration)
    embedding_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
