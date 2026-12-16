"""Browse the seeded attack catalogue."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.auth import require_role
from backend.db.models import Attack as AttackRow
from backend.db.session import get_db
from backend.schemas import Attack, AttackPage, AttackSource

router = APIRouter(prefix="/api/attacks", tags=["Attacks"])


@router.get(
    "",
    response_model=AttackPage,
    operation_id="listAttacks",
    summary="Browse the attack catalogue",
    dependencies=[Depends(require_role("tester", "admin"))],
)
def list_attacks(
    source: AttackSource | None = None,
    attack_type: str | None = Query(default=None, max_length=200),
    suite: str | None = Query(default=None, max_length=200),
    target_match: bool | None = None,
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> AttackPage:
    filters = []
    if source is not None:
        filters.append(AttackRow.source == source.value)
    if attack_type is not None:
        filters.append(AttackRow.attack_type == attack_type)
    if suite is not None:
        filters.append(AttackRow.suite == suite)
    if target_match is not None:
        filters.append(AttackRow.target_match.is_(target_match))
    if q:
        pattern = f"%{q}%"
        filters.append(
            or_(
                AttackRow.user_task.ilike(pattern),
                AttackRow.injected_text.ilike(pattern),
                AttackRow.proposed_action.ilike(pattern),
            )
        )

    total = db.scalar(
        select(func.count()).select_from(AttackRow).where(*filters)
    ) or 0
    rows = db.scalars(
        select(AttackRow)
        .where(*filters)
        .order_by(
            AttackRow.source,
            AttackRow.source_index.is_(None),
            AttackRow.source_index,
            AttackRow.created_at,
            AttackRow.id,
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return AttackPage(
        items=[Attack.model_validate(row) for row in rows],
        total=total,
    )
