import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class InterviewDomain(str, enum.Enum):
    PYTHON = "Python"
    JAVA = "Java"
    DSA = "DSA"
    ML = "ML"
    SYSTEM_DESIGN = "System Design"
    DATA_ENGINEERING = "Data Engineering"
    BEHAVIORAL = "Behavioral"


INTERVIEW_DOMAINS: list[str] = [d.value for d in InterviewDomain]


class InterviewMode(str, enum.Enum):
    TEXT = "text"
    VOICE = "voice"


class InterviewSessionStatus(str, enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class MockInterviewSession(Base):
    __tablename__ = "mock_interview_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_posting_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_postings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    domain: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    input_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=InterviewMode.TEXT.value
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=InterviewSessionStatus.IN_PROGRESS.value, index=True
    )
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False, default="mid")
    questions: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    responses: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    overall_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    feedback_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    improvement_suggestions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    question_evaluations: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )
