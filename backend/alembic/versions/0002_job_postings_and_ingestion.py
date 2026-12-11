"""Add job_postings and job_ingestion_runs tables

Revision ID: 0002_job_postings
Revises: 0001_initial
Create Date: 2026-12-11 01:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0002_job_postings"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_postings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=False),
        sa.Column("source_provider", sa.String(length=64), nullable=False),
        sa.Column("dedup_key", sa.String(length=512), nullable=False),
        sa.Column("job_title", sa.String(length=255), nullable=False),
        sa.Column("company", sa.String(length=255), nullable=False),
        sa.Column("location", sa.String(length=255), nullable=False),
        sa.Column("workplace_type", sa.String(length=32), nullable=False),
        sa.Column("experience_level", sa.String(length=32), nullable=False),
        sa.Column("salary_min", sa.Integer(), nullable=True),
        sa.Column("salary_max", sa.Integer(), nullable=True),
        sa.Column("salary_currency", sa.String(length=10), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("requirements", sa.JSON(), nullable=False),
        sa.Column("posting_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("original_application_url", sa.String(length=1024), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_provider", "external_id", name="uq_job_provider_external_id"),
    )
    op.create_index("ix_job_postings_source_provider", "job_postings", ["source_provider"])
    op.create_index("ix_job_postings_dedup_key", "job_postings", ["dedup_key"])
    op.create_index("ix_job_postings_job_title", "job_postings", ["job_title"])
    op.create_index("ix_job_postings_company", "job_postings", ["company"])
    op.create_index("ix_job_postings_location", "job_postings", ["location"])
    op.create_index("ix_job_postings_workplace_type", "job_postings", ["workplace_type"])
    op.create_index("ix_job_postings_experience_level", "job_postings", ["experience_level"])
    op.create_index("ix_job_postings_salary_min", "job_postings", ["salary_min"])
    op.create_index("ix_job_postings_salary_max", "job_postings", ["salary_max"])
    op.create_index("ix_job_postings_posting_date", "job_postings", ["posting_date"])
    op.create_index("ix_job_postings_expires_at", "job_postings", ["expires_at"])
    op.create_index("ix_job_postings_is_active", "job_postings", ["is_active"])

    op.create_table(
        "job_ingestion_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("fetched_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deduplicated_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("expired_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_job_ingestion_runs_provider_name", "job_ingestion_runs", ["provider_name"])


def downgrade() -> None:
    op.drop_table("job_ingestion_runs")
    op.drop_table("job_postings")
