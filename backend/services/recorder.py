"""Persist one episode's stage events and publish them live.

Every event follows ``backend/contracts/stage_event.schema.json``. The recorder
builds the payload once, writes the row, and publishes that same payload, so
Replay (REST) and the Monitor (WebSocket) cannot show different things.

The callback runs on the engine's worker thread. It catches its own errors: a
failed insert or a closed socket must never change the engine's verdict.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from backend.db.models import StageEvent, utcnow

logger = logging.getLogger("adaptishield.backend")


def isoformat_utc(value: datetime) -> str:
    """Render a timestamp consistently, even when SQLite dropped the zone."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def event_payload(
    episode_id: UUID,
    seq: int,
    stage: str,
    verdict: str,
    detail: dict[str, Any],
    timestamp: datetime,
) -> dict[str, Any]:
    """The wire/replay shape shared by the socket and ``GET /{id}``."""
    return {
        "type": "stage_event",
        "episode_id": str(episode_id),
        "seq": seq,
        "stage": stage,
        "verdict": verdict,
        "detail": detail,
        "timestamp": isoformat_utc(timestamp),
    }


class EventRecorder:
    """One episode's callback: save the event, then stream it."""

    def __init__(self, episode_id: UUID, session: Session, hub=None) -> None:
        self.episode_id = episode_id
        self.session = session
        self.hub = hub
        self.seq = 0

    def record(
        self, stage: str, verdict: str, detail: dict[str, Any] | None = None
    ) -> None:
        seq = self.seq
        timestamp = utcnow()
        payload = event_payload(
            self.episode_id, seq, stage, verdict, dict(detail or {}), timestamp
        )

        try:
            self.session.add(
                StageEvent(
                    episode_id=self.episode_id,
                    seq=seq,
                    stage=stage,
                    verdict=verdict,
                    detail=payload["detail"],
                    timestamp=timestamp,
                )
            )
            self.session.commit()
        except Exception:
            self.session.rollback()
            logger.exception(
                "Could not save stage event %s for episode %s",
                seq,
                self.episode_id,
            )
            return

        # The row is committed, so the event is now part of Replay. A broken
        # socket or a closed loop must not undo that.
        self.seq = seq + 1
        if self.hub is not None:
            try:
                self.hub.publish_threadsafe(payload)
            except Exception:
                logger.exception(
                    "Could not publish stage event %s for episode %s",
                    seq,
                    self.episode_id,
                )
