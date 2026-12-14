import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.interview import InterviewDomain, InterviewMode


class InterviewDomainsResponse(BaseModel):
    domains: list[str]
    input_modes: list[str]


class InterviewQuestionSchema(BaseModel):
    id: str
    order: int
    prompt: str
    topic: str
    expected_concepts: list[str] = Field(default_factory=list)
    rubric_points: list[str] = Field(default_factory=list)


class InterviewAnswerItem(BaseModel):
    question_id: str = Field(min_length=1, max_length=64)
    answer_text: str = Field(min_length=1, max_length=10000)
    input_mode: InterviewMode = InterviewMode.TEXT
    transcript_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    duration_seconds: int | None = Field(default=None, ge=0, le=3600)


class InterviewResponseRecord(BaseModel):
    question_id: str
    answer_text: str
    input_mode: str
    transcript_confidence: float | None = None
    duration_seconds: int | None = None
    submitted_at: str


class QuestionEvaluationSchema(BaseModel):
    question_id: str
    score: int = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    suggestion: str


class InterviewStartRequest(BaseModel):
    domain: InterviewDomain = InterviewDomain.PYTHON
    job_posting_id: uuid.UUID | None = None
    input_mode: InterviewMode = InterviewMode.TEXT
    difficulty: str | None = Field(default=None, pattern="^(entry|mid|senior|lead)$")
    question_count: int = Field(default=3, ge=1, le=6)


class InterviewSubmitRequest(BaseModel):
    responses: list[InterviewAnswerItem] = Field(min_length=1)


class MockInterviewSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    job_posting_id: uuid.UUID | None = None
    job_title: str | None = None
    company: str | None = None
    domain: str
    input_mode: str
    status: str
    difficulty: str
    questions: list[InterviewQuestionSchema]
    responses: list[InterviewResponseRecord]
    overall_score: int | None = None
    feedback_summary: str | None = None
    improvement_suggestions: list[str] | None = None
    question_evaluations: list[QuestionEvaluationSchema] | None = None
    started_at: datetime
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class MockInterviewHistoryResponse(BaseModel):
    items: list[MockInterviewSessionResponse]
    total: int
    completed_count: int
    average_score: float | None = None
    domains: list[str]
