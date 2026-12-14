"""Add notifications, automation_preferences, and follow-up/deadline columns

Revision ID: 0006_notifications_and_followups
Revises: 0005_job_applications
Create Date: 2026-12-14 14:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0006_notifications_and_followups"
down_revision: Union[str, None] = "0005_job_applications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("email_sent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("email_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dedup_key", sa.String(length=255), nullable=True),
        sa.Column("related_entity_type", sa.String(length=64), nullable=True),
        sa.Column("related_entity_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_event_type", "notifications", ["event_type"])
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"])
    op.create_index("ix_notifications_dedup_key", "notifications", ["dedup_key"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])

    op.create_table(
        "automation_preferences",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("email_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("job_match_min_score", sa.Integer(), nullable=False, server_default="70"),
        sa.Column("deadline_reminder_hours", sa.Integer(), nullable=False, server_default="48"),
        sa.Column("interview_reminder_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("follow_up_business_days", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_automation_preferences_user_id",
        "automation_preferences",
        ["user_id"],
        unique=True,
    )

    op.add_column(
        "job_applications",
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "job_applications",
        sa.Column("interview_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_job_applications_deadline_at", "job_applications", ["deadline_at"])
    op.create_index("ix_job_applications_interview_at", "job_applications", ["interview_at"])

    op.add_column(
        "outreach_email_drafts",
        sa.Column("is_follow_up", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "outreach_email_drafts",
        sa.Column(
            "parent_draft_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("outreach_email_drafts.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "outreach_email_drafts",
        sa.Column("gmail_thread_id", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "outreach_email_drafts",
        sa.Column("reply_detected_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "outreach_email_drafts",
        sa.Column("follow_up_generated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_outreach_email_drafts_parent_draft_id",
        "outreach_email_drafts",
        ["parent_draft_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_outreach_email_drafts_parent_draft_id", table_name="outreach_email_drafts")
    op.drop_column("outreach_email_drafts", "follow_up_generated_at")
    op.drop_column("outreach_email_drafts", "reply_detected_at")
    op.drop_column("outreach_email_drafts", "gmail_thread_id")
    op.drop_column("outreach_email_drafts", "parent_draft_id")
    op.drop_column("outreach_email_drafts", "is_follow_up")

    op.drop_index("ix_job_applications_interview_at", table_name="job_applications")
    op.drop_index("ix_job_applications_deadline_at", table_name="job_applications")
    op.drop_column("job_applications", "interview_at")
    op.drop_column("job_applications", "deadline_at")

    op.drop_index("ix_automation_preferences_user_id", table_name="automation_preferences")
    op.drop_table("automation_preferences")

    op.drop_index("ix_notifications_created_at", table_name="notifications")
    op.drop_index("ix_notifications_dedup_key", table_name="notifications")
    op.drop_index("ix_notifications_is_read", table_name="notifications")
    op.drop_index("ix_notifications_event_type", table_name="notifications")
    op.drop_index("ix_notifications_user_id", table_name="notifications")
    op.drop_table("notifications")
