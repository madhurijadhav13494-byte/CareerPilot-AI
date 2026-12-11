"""Add recruiter_contacts, outreach_email_drafts, and linkedin_outreach_drafts tables

Revision ID: 0004_recruiter_and_outreach
Revises: 0003_tailored_resumes
Create Date: 2026-12-11 18:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0004_recruiter_and_outreach"
down_revision: Union[str, None] = "0003_tailored_resumes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "recruiter_contacts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("company", sa.String(length=255), nullable=False),
        sa.Column(
            "job_posting_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("job_postings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("designation", sa.String(length=255), nullable=False),
        sa.Column("department", sa.String(length=255), nullable=False),
        sa.Column("public_email", sa.String(length=320), nullable=True),
        sa.Column("profile_url", sa.String(length=1024), nullable=False),
        sa.Column("source_directory", sa.String(length=128), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recruiter_contacts_company", "recruiter_contacts", ["company"])
    op.create_index(
        "ix_recruiter_contacts_job_posting_id", "recruiter_contacts", ["job_posting_id"]
    )

    op.create_table(
        "outreach_email_drafts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recruiter_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("recruiter_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "job_posting_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("job_postings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "tailored_resume_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("tailored_resumes.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("recipient_email", sa.String(length=320), nullable=False),
        sa.Column("recipient_name", sa.String(length=255), nullable=True),
        sa.Column("subject", sa.String(length=512), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("attachment_format", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("gmail_message_id", sa.String(length=255), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_outreach_email_drafts_user_id", "outreach_email_drafts", ["user_id"])
    op.create_index(
        "ix_outreach_email_drafts_recruiter_id", "outreach_email_drafts", ["recruiter_id"]
    )
    op.create_index(
        "ix_outreach_email_drafts_job_posting_id", "outreach_email_drafts", ["job_posting_id"]
    )
    op.create_index(
        "ix_outreach_email_drafts_tailored_resume_id",
        "outreach_email_drafts",
        ["tailored_resume_id"],
    )
    op.create_index("ix_outreach_email_drafts_status", "outreach_email_drafts", ["status"])

    op.create_table(
        "linkedin_outreach_drafts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recruiter_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("recruiter_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "job_posting_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("job_postings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("connection_note", sa.String(length=300), nullable=False),
        sa.Column("follow_up_message", sa.Text(), nullable=False),
        sa.Column("connection_note_length", sa.Integer(), nullable=False),
        sa.Column("follow_up_length", sa.Integer(), nullable=False),
        sa.Column("copied_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_linkedin_outreach_drafts_user_id", "linkedin_outreach_drafts", ["user_id"]
    )
    op.create_index(
        "ix_linkedin_outreach_drafts_recruiter_id",
        "linkedin_outreach_drafts",
        ["recruiter_id"],
    )
    op.create_index(
        "ix_linkedin_outreach_drafts_job_posting_id",
        "linkedin_outreach_drafts",
        ["job_posting_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_linkedin_outreach_drafts_job_posting_id", table_name="linkedin_outreach_drafts"
    )
    op.drop_index("ix_linkedin_outreach_drafts_recruiter_id", table_name="linkedin_outreach_drafts")
    op.drop_index("ix_linkedin_outreach_drafts_user_id", table_name="linkedin_outreach_drafts")
    op.drop_table("linkedin_outreach_drafts")

    op.drop_index("ix_outreach_email_drafts_status", table_name="outreach_email_drafts")
    op.drop_index(
        "ix_outreach_email_drafts_tailored_resume_id", table_name="outreach_email_drafts"
    )
    op.drop_index("ix_outreach_email_drafts_job_posting_id", table_name="outreach_email_drafts")
    op.drop_index("ix_outreach_email_drafts_recruiter_id", table_name="outreach_email_drafts")
    op.drop_index("ix_outreach_email_drafts_user_id", table_name="outreach_email_drafts")
    op.drop_table("outreach_email_drafts")

    op.drop_index("ix_recruiter_contacts_job_posting_id", table_name="recruiter_contacts")
    op.drop_index("ix_recruiter_contacts_company", table_name="recruiter_contacts")
    op.drop_table("recruiter_contacts")
