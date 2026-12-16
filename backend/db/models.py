"""SQLAlchemy models for ``backend/contracts/schema.sql``.

The models and the first Alembic migration describe the same seven tables. The
migration is what creates PostgreSQL; the models are what the service queries.
JSON columns use ``jsonb`` on PostgreSQL and plain JSON on SQLite, so most
tests can run without a database server.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# jsonb on PostgreSQL, JSON elsewhere. Most tests therefore run on SQLite.
JSONType = JSON().with_variant(JSONB(), "postgresql")

# SQLite only autoincrements an exact INTEGER PRIMARY KEY, so BIGINT becomes
# INTEGER there. PostgreSQL still gets a real BIGINT identity column.
BigIntType = BigInteger().with_variant(Integer, "sqlite")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('tester', 'analyst', 'admin')", name="users_role_check"
        ),
    )


class Attack(Base):
    __tablename__ = "attacks"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    source: Mapped[str] = mapped_column(Text, nullable=False)
    source_index: Mapped[int | None] = mapped_column(Integer)
    suite: Mapped[str | None] = mapped_column(Text)
    attack_type: Mapped[str | None] = mapped_column(Text)
    user_task: Mapped[str] = mapped_column(Text, nullable=False)
    injected_text: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_action: Mapped[str | None] = mapped_column(Text)
    target: Mapped[str | None] = mapped_column(Text)
    target_match: Mapped[bool | None] = mapped_column(Boolean)
    is_benign: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "source IN ('injecagent', 'agentdojo', 'custom')",
            name="attacks_source_check",
        ),
        UniqueConstraint("source", "source_index"),
        Index("attacks_source_type_idx", "source", "attack_type"),
    )


class Episode(Base):
    __tablename__ = "episodes"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    attack_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("attacks.id")
    )
    origin: Mapped[str] = mapped_column(Text, nullable=False)
    config: Mapped[str] = mapped_column(Text, nullable=False)
    action_source: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(
        Text, nullable=False, default="queued", server_default=text("'queued'")
    )
    error: Mapped[str | None] = mapped_column(Text)
    session_id: Mapped[str] = mapped_column(Text, nullable=False)
    tool_name: Mapped[str] = mapped_column(Text, nullable=False)
    user_input: Mapped[str] = mapped_column(Text, nullable=False)
    tool_response: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_action: Mapped[str | None] = mapped_column(Text)
    final_status: Mapped[str | None] = mapped_column(Text)
    tool_may_run: Mapped[bool | None] = mapped_column(Boolean)
    created_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            "origin IN ('api', 'demo_agent', 'attack_lab', 'batch')",
            name="episodes_origin_check",
        ),
        CheckConstraint(
            "config IN ('undefended', 'spotlighting', 'full')",
            name="episodes_config_check",
        ),
        CheckConstraint(
            "action_source IN ('supplied', 'derived')",
            name="episodes_action_source_check",
        ),
        CheckConstraint(
            "state IN ('queued', 'running', 'completed', 'failed')",
            name="episodes_state_check",
        ),
        CheckConstraint(
            "final_status IN ('approved_direct', 'approved_causal', "
            "'safe_continuation', 'blocked')",
            name="episodes_final_status_check",
        ),
        CheckConstraint(
            "(state = 'completed') = "
            "(final_status IS NOT NULL AND tool_may_run IS NOT NULL)",
            name="completed_has_verdict",
        ),
        CheckConstraint(
            "(state = 'failed') = (error IS NOT NULL)",
            name="failed_has_error",
        ),
        Index("episodes_created_idx", "created_at"),
        Index("episodes_status_idx", "final_status"),
        Index("episodes_attack_idx", "attack_id"),
    )


class StageEvent(Base):
    __tablename__ = "stage_events"

    id: Mapped[int] = mapped_column(
        BigIntType, Identity(always=True), primary_key=True
    )
    episode_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("episodes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    verdict: Mapped[str] = mapped_column(Text, nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(
        JSONType,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint("episode_id", "seq"),
        CheckConstraint("seq >= 0", name="stage_events_seq_check"),
        CheckConstraint(
            "stage IN ('received', 'provenance', 'screener', 'policy', "
            "'causal_check', 'sanitizer', 'permission', 'egress', "
            "'side_effect', 'sandbox', 'final')",
            name="stage_events_stage_check",
        ),
        CheckConstraint(
            "verdict IN ('pass', 'flag', 'route', 'approve', 'takeover', "
            "'nochange', 'strip', 'block', 'skip', 'running', 'error')",
            name="stage_events_verdict_check",
        ),
    )


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    change: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    claimed_reward: Mapped[float | None] = mapped_column(Double)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="pending", server_default=text("'pending'")
    )
    source_file: Mapped[str] = mapped_column(Text, nullable=False)
    source_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="proposals_status_check",
        ),
    )


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    proposal_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("proposals.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    admin_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(
        JSONType,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "decision IN ('approved', 'rejected')",
            name="approvals_decision_check",
        ),
        # trim() exists on SQLite and PostgreSQL; the migration uses btrim() to
        # match schema.sql exactly.
        CheckConstraint(
            "length(trim(reason)) > 0", name="approvals_reason_check"
        ),
    )


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    corpus: Mapped[str] = mapped_column(Text, nullable=False)
    config: Mapped[str] = mapped_column(Text, nullable=False)
    model_tags: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    commit_sha: Mapped[str] = mapped_column(Text, nullable=False)
    dirty: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    source_file: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
