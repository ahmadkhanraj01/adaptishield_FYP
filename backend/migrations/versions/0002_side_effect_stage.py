"""Allow the Layer 4 side-effect gate's stage in stage_events.

Workstream D1 adds one stage, `side_effect`, emitted only when
PipelineConfig.side_effect_gate is on. The stage list is a CHECK constraint, so
it is dropped and recreated with the new value. No table or row changes.

Downgrade restores the old list. It fails if any `side_effect` row exists,
which is deliberate: stage_events is history, and silently deleting rows to
make a downgrade pass would rewrite it.

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels = None
depends_on = None

_OLD = ("stage IN ('received', 'provenance', 'screener', 'policy', "
        "'causal_check', 'sanitizer', 'permission', 'egress', 'sandbox', "
        "'final')")
_NEW = ("stage IN ('received', 'provenance', 'screener', 'policy', "
        "'causal_check', 'sanitizer', 'permission', 'egress', "
        "'side_effect', 'sandbox', 'final')")


def upgrade() -> None:
    op.drop_constraint("stage_events_stage_check", "stage_events", type_="check")
    op.create_check_constraint("stage_events_stage_check", "stage_events", _NEW)


def downgrade() -> None:
    op.drop_constraint("stage_events_stage_check", "stage_events", type_="check")
    op.create_check_constraint("stage_events_stage_check", "stage_events", _OLD)
