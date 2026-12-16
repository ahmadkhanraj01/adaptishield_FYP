"""Per-group rates for the Analytics screen.

The numbers come from this service's own completed episodes, joined to the
attack catalogue so ground truth (source, type, target stratum) is never guessed.
Sources are never pooled and an unmeasured rate is null, not zero.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.auth import require_role
from backend.db.session import get_db
from backend.schemas import AnalyticsSummary, AttackSource, Config
from backend.services.analytics import summary

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get(
    "/summary",
    response_model=AnalyticsSummary,
    operation_id="analyticsSummary",
    summary="Rates per source, setup, attack type and target stratum",
    dependencies=[Depends(require_role("analyst", "admin"))],
)
def analytics_summary(
    source: AttackSource | None = None,
    config: Config | None = None,
    db: Session = Depends(get_db),
) -> AnalyticsSummary:
    return summary(db, source=source, config=config)
