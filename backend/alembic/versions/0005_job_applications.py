"""Add job_applications and application_activities tables

Revision ID: 0005_job_applications
Revises: 0004_recruiter_and_outreach
Create Date: 2026-12-14 13:30:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0005_job_applications"
down_revision: Union[str, None] = "0004_recruiter_and_outreach"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_applications",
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
            sa.ForeignKey("job_postings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "tailored_resume_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("tailored_resumes.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("cover_letter_text", sa.Text(), nullable=True),
        sa.Column("form_answers", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "job_posting_id", name="uq_user_job_application"),
    )
    op.create_index("ix_job_applications_user_id", "job_applications", ["user_id"])
    op.create_index("ix_job_applications_job_posting_id", "job_applications", ["job_posting_id"])
    op.create_index(
        "ix_job_applications_tailored_resume_id", "job_applications", ["tailored_resume_id"]
    )
    op.create_index("ix_job_applications_status", "job_applications", ["status"])

    op.create_table(
        "application_activities",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "application_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("job_applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("activity_type", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=64), nullable=True),
        sa.Column("to_status", sa.String(length=64), nullable=True),
        sa.Column("summary", sa.String(length=512), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_application_activities_application_id", "application_activities", ["application_id"]
    )
    op.create_index("ix_application_activities_user_id", "application_activities", ["user_id"])
    op.create_index(
        "ix_application_activities_created_at", "application_activities", ["created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_application_activities_created_at", table_name="application_activities")
    op.drop_index("ix_application_activities_user_id", table_name="application_activities")
    op.drop_index("ix_application_activities_application_id", table_name="application_activities")
    op.drop_table("application_activities")

    op.drop_index("ix_job_applications_status", table_name="job_applications")
    op.drop_index("ix_job_applications_tailored_resume_id", table_name="job_applications")
    op.drop_index("ix_job_applications_job_posting_id", table_name="job_applications")
    op.drop_index("ix_job_applications_user_id", table_name="job_applications")
    op.drop_table("job_applications")
