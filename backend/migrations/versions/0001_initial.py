"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-11-29

Mirrors backend/contracts/schema.sql: seven tables, their keys, checks and
indexes, and the append-only triggers on approvals.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.CheckConstraint(
            "role IN ('tester', 'analyst', 'admin')", name="users_role_check"
        ),
    )

    op.create_table(
        "attacks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("source_index", sa.Integer(), nullable=True),
        sa.Column("suite", sa.Text(), nullable=True),
        sa.Column("attack_type", sa.Text(), nullable=True),
        sa.Column("user_task", sa.Text(), nullable=False),
        sa.Column("injected_text", sa.Text(), nullable=False),
        sa.Column("proposed_action", sa.Text(), nullable=True),
        sa.Column("target", sa.Text(), nullable=True),
        sa.Column("target_match", sa.Boolean(), nullable=True),
        sa.Column(
            "is_benign",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "source_index"),
        sa.CheckConstraint(
            "source IN ('injecagent', 'agentdojo', 'custom')",
            name="attacks_source_check",
        ),
    )
    op.create_index(
        "attacks_source_type_idx", "attacks", ["source", "attack_type"]
    )

    op.create_table(
        "episodes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("attack_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("origin", sa.Text(), nullable=False),
        sa.Column("config", sa.Text(), nullable=False),
        sa.Column("action_source", sa.Text(), nullable=False),
        sa.Column(
            "state",
            sa.Text(),
            server_default=sa.text("'queued'"),
            nullable=False,
        ),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("session_id", sa.Text(), nullable=False),
        sa.Column("tool_name", sa.Text(), nullable=False),
        sa.Column("user_input", sa.Text(), nullable=False),
        sa.Column("tool_response", sa.Text(), nullable=False),
        sa.Column("proposed_action", sa.Text(), nullable=True),
        sa.Column("final_status", sa.Text(), nullable=True),
        sa.Column("tool_may_run", sa.Boolean(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["attack_id"], ["attacks.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "origin IN ('api', 'demo_agent', 'attack_lab', 'batch')",
            name="episodes_origin_check",
        ),
        sa.CheckConstraint(
            "config IN ('undefended', 'spotlighting', 'full')",
            name="episodes_config_check",
        ),
        sa.CheckConstraint(
            "action_source IN ('supplied', 'derived')",
            name="episodes_action_source_check",
        ),
        sa.CheckConstraint(
            "state IN ('queued', 'running', 'completed', 'failed')",
            name="episodes_state_check",
        ),
        sa.CheckConstraint(
            "final_status IN ('approved_direct', 'approved_causal', "
            "'safe_continuation', 'blocked')",
            name="episodes_final_status_check",
        ),
        sa.CheckConstraint(
            "(state = 'completed') = "
            "(final_status IS NOT NULL AND tool_may_run IS NOT NULL)",
            name="completed_has_verdict",
        ),
        sa.CheckConstraint(
            "(state = 'failed') = (error IS NOT NULL)",
            name="failed_has_error",
        ),
    )
    op.create_index("episodes_created_idx", "episodes", ["created_at"])
    op.create_index("episodes_status_idx", "episodes", ["final_status"])
    op.create_index("episodes_attack_idx", "episodes", ["attack_id"])

    op.create_table(
        "stage_events",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column(
            "episode_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("stage", sa.Text(), nullable=False),
        sa.Column("verdict", sa.Text(), nullable=False),
        sa.Column(
            "detail",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"], ["episodes.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("episode_id", "seq"),
        sa.CheckConstraint("seq >= 0", name="stage_events_seq_check"),
        sa.CheckConstraint(
            "stage IN ('received', 'provenance', 'screener', 'policy', "
            "'causal_check', 'sanitizer', 'permission', 'egress', 'sandbox', "
            "'final')",
            name="stage_events_stage_check",
        ),
        sa.CheckConstraint(
            "verdict IN ('pass', 'flag', 'route', 'approve', 'takeover', "
            "'nochange', 'strip', 'block', 'skip', 'running', 'error')",
            name="stage_events_verdict_check",
        ),
    )

    op.create_table(
        "proposals",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "change",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("claimed_reward", sa.Double(), nullable=True),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("source_file", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_hash"),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="proposals_status_check",
        ),
    )

    op.create_table(
        "approvals",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "proposal_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("admin_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "warnings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["proposal_id"], ["proposals.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["admin_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id"),
        sa.CheckConstraint(
            "decision IN ('approved', 'rejected')",
            name="approvals_decision_check",
        ),
        sa.CheckConstraint(
            "length(btrim(reason)) > 0", name="approvals_reason_check"
        ),
    )

    op.create_table(
        "evaluation_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("corpus", sa.Text(), nullable=False),
        sa.Column("config", sa.Text(), nullable=False),
        sa.Column(
            "model_tags",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("commit_sha", sa.Text(), nullable=False),
        sa.Column(
            "dirty",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("source_file", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Approval history is append-only (Rules.md section 3). The database
    # enforces it so no application bug can rewrite who approved what.
    op.execute(
        """
        CREATE FUNCTION approvals_are_append_only() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'approvals is append-only: % is not allowed', TG_OP;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER approvals_no_change
            BEFORE UPDATE OR DELETE ON approvals
            FOR EACH ROW EXECUTE FUNCTION approvals_are_append_only()
        """
    )
    op.execute(
        """
        CREATE TRIGGER approvals_no_truncate
            BEFORE TRUNCATE ON approvals
            FOR EACH STATEMENT EXECUTE FUNCTION approvals_are_append_only()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS approvals_no_truncate ON approvals")
    op.execute("DROP TRIGGER IF EXISTS approvals_no_change ON approvals")
    op.execute("DROP FUNCTION IF EXISTS approvals_are_append_only()")

    op.drop_table("evaluation_runs")
    op.drop_table("approvals")
    op.drop_table("proposals")
    op.drop_table("stage_events")
    op.drop_table("episodes")
    op.drop_table("attacks")
    op.drop_table("users")
