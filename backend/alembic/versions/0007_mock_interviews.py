"""Add mock_interview_sessions table

Revision ID: 0007_mock_interviews
Revises: 0006_notifications_and_followups
Create Date: 2026-12-14 14:15:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0007_mock_interviews"
down_revision: Union[str, None] = "0006_notifications_and_followups"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mock_interview_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_posting_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("job_postings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("domain", sa.String(length=64), nullable=False),
        sa.Column("input_mode", sa.String(length=32), nullable=False, server_default="text"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="in_progress"),
        sa.Column("difficulty", sa.String(length=32), nullable=False, server_default="mid"),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("responses", sa.JSON(), nullable=False),
        sa.Column("overall_score", sa.Integer(), nullable=True),
        sa.Column("feedback_summary", sa.Text(), nullable=True),
        sa.Column("improvement_suggestions", sa.JSON(), nullable=True),
        sa.Column("question_evaluations", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_mock_interview_sessions_user_id", "mock_interview_sessions", ["user_id"])
    op.create_index(
        "ix_mock_interview_sessions_job_posting_id", "mock_interview_sessions", ["job_posting_id"]
    )
    op.create_index("ix_mock_interview_sessions_domain", "mock_interview_sessions", ["domain"])
    op.create_index("ix_mock_interview_sessions_status", "mock_interview_sessions", ["status"])
    op.create_index(
        "ix_mock_interview_sessions_created_at", "mock_interview_sessions", ["created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_mock_interview_sessions_created_at", table_name="mock_interview_sessions")
    op.drop_index("ix_mock_interview_sessions_status", table_name="mock_interview_sessions")
    op.drop_index("ix_mock_interview_sessions_domain", table_name="mock_interview_sessions")
    op.drop_index("ix_mock_interview_sessions_job_posting_id", table_name="mock_interview_sessions")
    op.drop_index("ix_mock_interview_sessions_user_id", table_name="mock_interview_sessions")
    op.drop_table("mock_interview_sessions")
