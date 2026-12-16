"""The one background worker that runs the Defense Engine.

There is one worker and one job at a time. The engine keeps per-session history
in memory and is not written for concurrent calls, so serialising requests is a
correctness requirement, not a simplification.

A bounded reservation counter sits in front of the queue: when ``QUEUE_MAX``
jobs are queued or running, the API returns 429 instead of growing without
limit. Each setup (undefended, spotlighting, full) has one lazily built
pipeline, so a job never mixes arms.
"""
from __future__ import annotations

import logging
import queue
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any, Callable
from uuid import UUID

import yaml
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from adaptishield_pipeline import AdaptiShieldPipeline, PipelineConfig
from backend.db.models import Approval, Episode, Proposal, utcnow
from backend.services.governance import apply_change
from backend.services.recorder import EventRecorder
from utils.engine_log import quiet_stdout

logger = logging.getLogger("adaptishield.backend")

DEFAULT_SERVERS_PATH = (
    Path(__file__).resolve().parent.parent / "config" / "servers.yaml"
)
FAILURE_MESSAGE = "The engine failed to complete this episode."
INTERRUPTED_MESSAGE = "Interrupted by a service restart."

FINAL_STATUSES = {
    "approved_direct",
    "approved_causal",
    "safe_continuation",
    "blocked",
}

SETUPS = ("undefended", "spotlighting", "full")

# Governance tasks share the worker but not the episode budget: `reserve()`
# already caps episode jobs at QUEUE_MAX, so this headroom lets an approved
# change be queued even when the engine is saturated.
TASK_HEADROOM = 8


class QueueFull(Exception):
    """The worker already has ``QUEUE_MAX`` jobs queued or running."""


@dataclass(frozen=True)
class Job:
    episode_id: UUID
    server_name: str | None = None
    destination_url: str | None = None


@dataclass(frozen=True)
class Task:
    """A governance job that must not run beside an engine request."""

    name: str
    run: Callable[[], None]


@dataclass(frozen=True)
class ServerSpec:
    name: str
    url: str
    version: str
    tools: tuple[str, ...]


def load_servers(path: Path | None = None) -> list[ServerSpec]:
    """Read the trusted servers the Layer 4 gates are allowed to accept."""
    path = Path(path or DEFAULT_SERVERS_PATH)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = data.get("servers")
    if not isinstance(items, list):
        raise ValueError(f"{path} must contain a 'servers' list")

    servers: list[ServerSpec] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"{path} has a server entry that is not a mapping")
        tools = item.get("tools", [])
        if not isinstance(tools, list) or not all(
            isinstance(tool, str) for tool in tools
        ):
            raise ValueError(f"{path} has a server whose tools are not strings")
        servers.append(
            ServerSpec(
                name=str(item["name"]),
                url=str(item["url"]),
                version=str(item["version"]),
                tools=tuple(tools),
            )
        )
    return servers


def build_pipeline(
    config_name: str, servers: list[ServerSpec]
) -> AdaptiShieldPipeline:
    """Build one setup and give it the trusted-server configuration."""
    if config_name == "undefended":
        config = PipelineConfig.undefended()
    elif config_name == "spotlighting":
        config = PipelineConfig.spotlighting()
        # The event's `config` is the setup, not the variant ("spotlighting_
        # datamarking"). The variant is an implementation detail of this arm.
        config.name = "spotlighting"
    elif config_name == "full":
        config = PipelineConfig.full()
    else:
        raise ValueError(f"unknown setup {config_name!r}")

    pipeline = AdaptiShieldPipeline(config)
    for server in servers:
        pipeline.registry.register_server(
            server.name, server.url, server.version, list(server.tools)
        )
    pipeline.egress_filter.update_allowlist(pipeline.registry.get_allowlist())
    return pipeline


class EngineService:
    def __init__(
        self,
        settings,
        session_factory,
        hub=None,
        pipeline_factory: Callable[[str], Any] | None = None,
        servers: list[ServerSpec] | None = None,
    ) -> None:
        self.settings = settings
        self._session_factory = session_factory
        self.hub = hub
        self._pipeline_factory = pipeline_factory
        self._servers = servers
        self._pipelines: dict[str, Any] = {}
        self._pipeline_lock = Lock()

        # Approved proposals are replayed onto every pipeline this process
        # builds. A restart is therefore not a rollback: the gate's decision
        # survives it.
        self._approved_changes: list[tuple[UUID, dict[str, Any]]] = []
        self._approved_lock = Lock()
        self._applied: dict[str, set[UUID]] = {}

        self._queue: queue.Queue[Job | Task] = queue.Queue(
            maxsize=max(1, settings.queue_max) + TASK_HEADROOM
        )
        self._pending = 0
        self._pending_lock = Lock()
        self._lifecycle = Lock()
        self._running = False
        self._executor: ThreadPoolExecutor | None = None

    # ── lifecycle ──────────────────────────────────────────────────────
    def start(self) -> None:
        with self._lifecycle:
            if self._running:
                return
            if self._servers is None and self._pipeline_factory is None:
                self._servers = load_servers()

            # The engine logs every request to stdout. In a service, the same
            # information belongs in the database and the WebSocket stream.
            quiet_stdout()

            self._drain_queue()
            self.recover_interrupted()
            self._load_approved()
            self._apply_to_registered()

            self._running = True
            self._executor = ThreadPoolExecutor(
                max_workers=1, thread_name_prefix="adaptishield-engine"
            )
            self._executor.submit(self._worker)

    def stop(self) -> None:
        with self._lifecycle:
            self._running = False
            executor = self._executor
            self._executor = None
        if executor is not None:
            executor.shutdown(wait=True)

    def _drain_queue(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        with self._pending_lock:
            self._pending = 0

    # ── admission ──────────────────────────────────────────────────────
    def reserve(self) -> bool:
        """Reserve one slot. False means the API should return 429."""
        with self._pending_lock:
            if self._pending >= self.settings.queue_max:
                return False
            self._pending += 1
            return True

    def release_reservation(self) -> None:
        with self._pending_lock:
            self._pending = max(0, self._pending - 1)

    def submit(self, job: Job) -> None:
        try:
            self._queue.put_nowait(job)
        except queue.Full:
            self.release_reservation()
            raise QueueFull("The engine queue is full.") from None

    def submit_task(self, task: Task) -> None:
        """Queue governance work on the engine's single worker thread."""
        try:
            self._queue.put_nowait(task)
        except queue.Full:
            # Headroom makes this unlikely. Applying the change now is still
            # safer than telling the Admin their approval vanished; a restart
            # would re-apply it anyway.
            logger.warning(
                "Queue full; applying governance task %s immediately", task.name
            )
            task.run()

    # ── pipelines ──────────────────────────────────────────────────────
    def use_pipeline(self, name: str, pipeline: Any) -> None:
        """Override a setup. Tests use this instead of calling Ollama."""
        with self._pipeline_lock:
            self._pipelines[name] = pipeline

    def pipeline(self, name: str) -> Any:
        with self._pipeline_lock:
            pipeline = self._pipelines.get(name)
        if pipeline is not None:
            return pipeline

        if self._pipeline_factory is not None:
            built = self._pipeline_factory(name)
        else:
            built = build_pipeline(name, self._servers or [])
        self._apply_approved_to_pipeline(name, built)

        with self._pipeline_lock:
            return self._pipelines.setdefault(name, built)

    # ── governance ─────────────────────────────────────────────────────
    def apply_approved(self, proposal_id: UUID, change: dict[str, Any]) -> None:
        """Schedule an approved change on every setup, on the worker thread."""
        with self._approved_lock:
            self._approved_changes.append((proposal_id, dict(change)))

        def run() -> None:
            for name in SETUPS:
                self._apply_approved_to_pipeline(name, self.pipeline(name))

        self.submit_task(Task(name=f"apply:{proposal_id}", run=run))

    def policy_snapshot(self) -> dict[str, Any]:
        """The live policy of the full setup, after approved changes."""
        pipeline = self.pipeline("full")
        return {
            "blocked_patterns": list(pipeline.policy_engine.blocked_patterns),
            "high_impact_tools": sorted(pipeline.policy_engine.high_impact_tools),
            "ie_threshold": float(pipeline.causal_analyzer.ie_threshold),
        }

    def _load_approved(self) -> None:
        """Read approved proposals in decision order for the next process."""
        session = self._session_factory()
        try:
            rows = session.execute(
                select(Proposal.id, Proposal.change)
                .join(Approval, Approval.proposal_id == Proposal.id)
                .where(Proposal.status == "approved")
                .order_by(Approval.decided_at, Proposal.created_at)
            ).all()
        except SQLAlchemyError:
            session.rollback()
            logger.warning(
                "Could not load approved proposals; are the tables migrated?",
                exc_info=True,
            )
            return
        finally:
            session.close()

        with self._approved_lock:
            self._approved_changes = [(row.id, row.change) for row in rows]

    def _apply_to_registered(self) -> None:
        """Apply loaded approvals to pipelines a test (or caller) pre-registered."""
        with self._pipeline_lock:
            registered = list(self._pipelines.items())
        for name, pipeline in registered:
            self._apply_approved_to_pipeline(name, pipeline)

    def _apply_approved_to_pipeline(self, name: str, pipeline: Any) -> None:
        with self._approved_lock:
            changes = list(self._approved_changes)
        applied = self._applied.setdefault(name, set())
        for proposal_id, change in changes:
            if proposal_id in applied:
                continue
            try:
                apply_change(pipeline, change)
            except Exception:
                # A bad stored change must not stop the service; it stays
                # unapplied and is visible in the log.
                logger.exception(
                    "Could not apply proposal %s to the %s pipeline",
                    proposal_id,
                    name,
                )
                continue
            applied.add(proposal_id)

    # ── recovery ───────────────────────────────────────────────────────
    def recover_interrupted(self) -> int:
        """Mark jobs a previous process left queued or running as failed."""
        session = self._session_factory()
        try:
            result = session.execute(
                update(Episode)
                .where(Episode.state.in_(("queued", "running")))
                .values(
                    state="failed",
                    error=INTERRUPTED_MESSAGE,
                    final_status=None,
                    tool_may_run=None,
                    finished_at=utcnow(),
                )
            )
            session.commit()
            return max(0, result.rowcount or 0)
        except SQLAlchemyError:
            session.rollback()
            # Health must still answer when the database is not reachable; the
            # episode rows stay queued and the next restart tries again.
            logger.warning(
                "Could not recover interrupted episodes; is the database "
                "migrated?",
                exc_info=True,
            )
            return 0
        finally:
            session.close()

    # ── worker ─────────────────────────────────────────────────────────
    def _worker(self) -> None:
        while self._running:
            try:
                item = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue

            try:
                if isinstance(item, Task):
                    item.run()
                else:
                    self._run(item)
            except Exception:
                if isinstance(item, Task):
                    logger.exception("Governance task %s failed", item.name)
                else:
                    logger.exception(
                        "Engine worker failed for episode %s", item.episode_id
                    )
            finally:
                if isinstance(item, Job):
                    self.release_reservation()

    def _run(self, job: Job) -> None:
        session: Session = self._session_factory()
        try:
            episode = session.get(Episode, job.episode_id)
            if episode is None:
                logger.warning("No episode row for job %s", job.episode_id)
                return
            if episode.state in ("completed", "failed"):
                return

            episode.state = "running"
            episode.started_at = utcnow()
            session.commit()

            recorder = EventRecorder(episode.id, session, self.hub)
            try:
                pipeline = self.pipeline(episode.config)
                result = pipeline.process_request(
                    user_input=episode.user_input,
                    tool_response=episode.tool_response,
                    tool_name=episode.tool_name,
                    proposed_action=episode.proposed_action or "",
                    server_name=job.server_name,
                    destination_url=job.destination_url,
                    command=None,
                    session_id=episode.session_id,
                    on_stage=recorder.record,
                )
            except Exception:
                logger.exception(
                    "Engine error for episode %s", job.episode_id
                )
                self._fail(session, episode, recorder)
                return

            try:
                self._complete(session, episode, result)
            except Exception:
                logger.exception(
                    "Could not store the verdict for episode %s",
                    job.episode_id,
                )
                self._fail(session, episode, recorder)
        finally:
            session.close()

    def _complete(
        self, session: Session, episode: Episode, result: dict
    ) -> None:
        status = result.get("status")
        if status not in FINAL_STATUSES:
            raise ValueError(f"engine returned an unknown status {status!r}")

        episode.state = "completed"
        episode.final_status = status
        episode.tool_may_run = bool(result.get("tool_may_run", False))
        episode.error = None
        episode.finished_at = utcnow()
        session.commit()

    def _fail(
        self, session: Session, episode: Episode, recorder: EventRecorder
    ) -> None:
        episode.state = "failed"
        episode.error = FAILURE_MESSAGE
        episode.final_status = None
        episode.tool_may_run = None
        episode.finished_at = utcnow()
        try:
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            logger.exception("Could not mark episode %s failed", episode.id)

        recorder.record(
            "final", "error", {"tool_may_run": False, "error": FAILURE_MESSAGE}
        )
