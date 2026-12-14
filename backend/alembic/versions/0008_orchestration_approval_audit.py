"""Add workflow_executions, approval_requests, external_action_executions, ai_agent_executions

Revision ID: 0008_orchestration_audit
Revises: 0007_mock_interviews
Create Date: 2026-12-14 15:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0008_orchestration_audit"
down_revision: Union[str, None] = "0007_mock_interviews"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workflow_executions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("workflow_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("current_step", sa.String(length=64), nullable=True),
        sa.Column("steps", sa.JSON(), nullable=False),
        sa.Column("input_payload", sa.JSON(), nullable=False),
        sa.Column("output_payload", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workflow_executions_user_id", "workflow_executions", ["user_id"])
    op.create_index(
        "ix_workflow_executions_workflow_type", "workflow_executions", ["workflow_type"]
    )
    op.create_index("ix_workflow_executions_status", "workflow_executions", ["status"])
    op.create_index("ix_workflow_executions_created_at", "workflow_executions", ["created_at"])

    op.create_table(
        "approval_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workflow_execution_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("workflow_executions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("payload_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("decision_method", sa.String(length=64), nullable=True),
        sa.Column("candidate_signature", sa.String(length=256), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_approval_requests_user_id", "approval_requests", ["user_id"])
    op.create_index(
        "ix_approval_requests_workflow_execution_id",
        "approval_requests",
        ["workflow_execution_id"],
    )
    op.create_index("ix_approval_requests_action_type", "approval_requests", ["action_type"])
    op.create_index("ix_approval_requests_status", "approval_requests", ["status"])
    op.create_index("ix_approval_requests_created_at", "approval_requests", ["created_at"])

    op.create_table(
        "external_action_executions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "approval_request_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("approval_requests.id", ondelete="CASCADE"),
            unique=True,
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="executed"),
        sa.Column("execution_result", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_external_action_executions_approval_request_id",
        "external_action_executions",
        ["approval_request_id"],
    )
    op.create_index(
        "ix_external_action_executions_user_id", "external_action_executions", ["user_id"]
    )
    op.create_index(
        "ix_external_action_executions_action_type", "external_action_executions", ["action_type"]
    )
    op.create_index(
        "ix_external_action_executions_status", "external_action_executions", ["status"]
    )
    op.create_index(
        "ix_external_action_executions_created_at", "external_action_executions", ["created_at"]
    )

    op.create_table(
        "ai_agent_executions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "workflow_execution_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("workflow_executions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("agent_name", sa.String(length=64), nullable=False),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "provider_name", sa.String(length=64), nullable=False, server_default="deterministic"
        ),
        sa.Column(
            "model_name", sa.String(length=128), nullable=False, server_default="careerpilot-v1"
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="completed"),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_agent_executions_user_id", "ai_agent_executions", ["user_id"])
    op.create_index(
        "ix_ai_agent_executions_workflow_execution_id",
        "ai_agent_executions",
        ["workflow_execution_id"],
    )
    op.create_index("ix_ai_agent_executions_agent_name", "ai_agent_executions", ["agent_name"])
    op.create_index("ix_ai_agent_executions_action_type", "ai_agent_executions", ["action_type"])
    op.create_index("ix_ai_agent_executions_status", "ai_agent_executions", ["status"])
    op.create_index("ix_ai_agent_executions_created_at", "ai_agent_executions", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_ai_agent_executions_created_at", table_name="ai_agent_executions")
    op.drop_index("ix_ai_agent_executions_status", table_name="ai_agent_executions")
    op.drop_index("ix_ai_agent_executions_action_type", table_name="ai_agent_executions")
    op.drop_index("ix_ai_agent_executions_agent_name", table_name="ai_agent_executions")
    op.drop_index(
        "ix_ai_agent_executions_workflow_execution_id", table_name="ai_agent_executions"
    )
    op.drop_index("ix_ai_agent_executions_user_id", table_name="ai_agent_executions")
    op.drop_table("ai_agent_executions")

    op.drop_index(
        "ix_external_action_executions_created_at", table_name="external_action_executions"
    )
    op.drop_index("ix_external_action_executions_status", table_name="external_action_executions")
    op.drop_index(
        "ix_external_action_executions_action_type", table_name="external_action_executions"
    )
    op.drop_index("ix_external_action_executions_user_id", table_name="external_action_executions")
    op.drop_index(
        "ix_external_action_executions_approval_request_id",
        table_name="external_action_executions",
    )
    op.drop_table("external_action_executions")

    op.drop_index("ix_approval_requests_created_at", table_name="approval_requests")
    op.drop_index("ix_approval_requests_status", table_name="approval_requests")
    op.drop_index("ix_approval_requests_action_type", table_name="approval_requests")
    op.drop_index("ix_approval_requests_workflow_execution_id", table_name="approval_requests")
    op.drop_index("ix_approval_requests_user_id", table_name="approval_requests")
    op.drop_table("approval_requests")

    op.drop_index("ix_workflow_executions_created_at", table_name="workflow_executions")
    op.drop_index("ix_workflow_executions_status", table_name="workflow_executions")
    op.drop_index("ix_workflow_executions_workflow_type", table_name="workflow_executions")
    op.drop_index("ix_workflow_executions_user_id", table_name="workflow_executions")
    op.drop_table("workflow_executions")
