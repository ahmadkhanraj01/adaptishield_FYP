"""Queue engine requests and read their recorded verdicts."""
from __future__ import annotations

from datetime import datetime
from time import monotonic, sleep
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import Principal, require_role
from backend.db.models import Attack as AttackRow
from backend.db.models import Episode as EpisodeRow
from backend.db.models import StageEvent
from backend.db.session import get_db
from backend.errors import ApiError
from backend.schemas import (
    AttackSource,
    Config,
    Episode,
    EpisodeAccepted,
    EpisodeCreate,
    EpisodePage,
    EpisodeSummary,
    FinalStatus,
    Origin,
)
from backend.services.engine import EngineService, Job, QueueFull
from backend.services.recorder import event_payload

router = APIRouter(prefix="/api/episodes", tags=["Episodes"])

# The longest `?wait=true` holds the response. The plan fixes this at 120 s.
WAIT_SECONDS = 120.0


def _wait_for_finish(db: Session, episode_id: UUID, timeout: float) -> bool:
    """Poll until the worker commits a terminal state, or the time runs out."""
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        db.rollback()
        state = db.scalar(
            select(EpisodeRow.state).where(EpisodeRow.id == episode_id)
        )
        if state in ("completed", "failed"):
            return True
        sleep(0.1)
    return False


def _episode_detail(db: Session, episode_id: UUID) -> Episode | None:
    episode = db.get(EpisodeRow, episode_id)
    if episode is None:
        return None

    rows = db.scalars(
        select(StageEvent)
        .where(StageEvent.episode_id == episode_id)
        .order_by(StageEvent.seq)
    ).all()
    events = [
        event_payload(
            row.episode_id,
            row.seq,
            row.stage,
            row.verdict,
            row.detail,
            row.timestamp,
        )
        for row in rows
    ]

    safe_action = None
    for row in rows:
        if row.stage == "final" and isinstance(row.detail, dict):
            candidate = row.detail.get("safe_action")
            if isinstance(candidate, str):
                safe_action = candidate

    return Episode(
        id=episode.id,
        state=episode.state,
        origin=episode.origin,
        config=episode.config,
        action_source=episode.action_source,
        tool_name=episode.tool_name,
        user_input=episode.user_input,
        attack_id=episode.attack_id,
        final_status=episode.final_status,
        tool_may_run=episode.tool_may_run,
        created_at=episode.created_at,
        finished_at=episode.finished_at,
        tool_response=episode.tool_response,
        proposed_action=episode.proposed_action,
        session_id=episode.session_id,
        safe_action=safe_action,
        error=episode.error,
        stage_events=events,
    )


@router.post(
    "",
    status_code=202,
    response_model=None,
    operation_id="createEpisode",
    summary="Queue one request for the Defense Engine",
    responses={200: {"model": Episode}, 202: {"model": EpisodeAccepted}},
)
def create_episode(
    payload: EpisodeCreate,
    request: Request,
    response: Response,
    wait: bool = False,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_role("tester", "admin")),
):
    engine: EngineService = request.app.state.engine

    if (
        payload.attack_id is not None
        and db.get(AttackRow, payload.attack_id) is None
    ):
        raise ApiError(422, "invalid_request", "Unknown attack_id.")

    if not engine.reserve():
        raise ApiError(
            429,
            "too_many_requests",
            "The engine queue is full.",
            headers={"Retry-After": "5"},
        )

    episode_id = uuid4()
    episode = EpisodeRow(
        id=episode_id,
        attack_id=payload.attack_id,
        origin="api",
        config=payload.config.value,
        action_source=(
            "derived"
            if payload.config is Config.SPOTLIGHTING
            else "supplied"
        ),
        state="queued",
        session_id=payload.session_id or str(episode_id),
        tool_name=payload.tool_name,
        user_input=payload.user_input,
        tool_response=payload.tool_response,
        proposed_action=payload.proposed_action,
        created_by=principal.id,
    )
    try:
        db.add(episode)
        db.commit()
        db.refresh(episode)
    except Exception:
        db.rollback()
        engine.release_reservation()
        raise

    try:
        engine.submit(
            Job(
                episode_id=episode.id,
                server_name=payload.server_name,
                destination_url=payload.destination_url,
            )
        )
    except QueueFull:
        engine.release_reservation()
        try:
            db.delete(episode)
            db.commit()
        except Exception:
            db.rollback()
        raise ApiError(
            429, "too_many_requests", "The engine queue is full."
        ) from None

    if wait and _wait_for_finish(db, episode.id, WAIT_SECONDS):
        response.status_code = 200
        detail = _episode_detail(db, episode.id)
        if detail is not None:
            return detail

    if wait:
        db.rollback()
        current = db.get(EpisodeRow, episode.id)
        state = current.state if current is not None else "queued"
    else:
        state = episode.state

    return EpisodeAccepted(episode_id=episode.id, state=state)


@router.get(
    "",
    response_model=EpisodePage,
    operation_id="listEpisodes",
    summary="List episodes",
    dependencies=[Depends(require_role("tester", "analyst", "admin"))],
)
def list_episodes(
    final_status: FinalStatus | None = None,
    source: AttackSource | None = None,
    attack_type: str | None = Query(default=None, max_length=200),
    origin: Origin | None = None,
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> EpisodePage:
    filters = []
    if final_status is not None:
        filters.append(EpisodeRow.final_status == final_status.value)
    if origin is not None:
        filters.append(EpisodeRow.origin == origin.value)
    if source is not None:
        filters.append(
            EpisodeRow.attack_id.in_(
                select(AttackRow.id).where(AttackRow.source == source.value)
            )
        )
    if attack_type is not None:
        filters.append(
            EpisodeRow.attack_id.in_(
                select(AttackRow.id).where(
                    AttackRow.attack_type == attack_type
                )
            )
        )
    if from_ is not None:
        filters.append(EpisodeRow.created_at >= from_)
    if to is not None:
        filters.append(EpisodeRow.created_at <= to)

    total = db.scalar(
        select(func.count()).select_from(EpisodeRow).where(*filters)
    ) or 0
    rows = db.scalars(
        select(EpisodeRow)
        .where(*filters)
        .order_by(EpisodeRow.created_at.desc(), EpisodeRow.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return EpisodePage(
        items=[EpisodeSummary.model_validate(row) for row in rows],
        total=total,
    )


@router.get(
    "/{id}",
    response_model=Episode,
    operation_id="getEpisode",
    summary="One episode with all its stage events, used by Replay",
    dependencies=[Depends(require_role("tester", "analyst", "admin"))],
)
def get_episode(id: UUID, db: Session = Depends(get_db)) -> Episode:
    detail = _episode_detail(db, id)
    if detail is None:
        raise ApiError(404, "not_found", "No such episode.")
    return detail
