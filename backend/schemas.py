"""Pydantic request and response models for the REST API.

Every model forbids unknown fields. In particular ``EpisodeCreate`` has no
``command`` field: a web request can never start a sandbox command (Phase 2
design, section 9).
"""
from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.settings import get_settings


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class Role(str, Enum):
    TESTER = "tester"
    ANALYST = "analyst"
    ADMIN = "admin"


class Config(str, Enum):
    UNDEFENDED = "undefended"
    SPOTLIGHTING = "spotlighting"
    FULL = "full"


class ActionSource(str, Enum):
    SUPPLIED = "supplied"
    DERIVED = "derived"


class Origin(str, Enum):
    API = "api"
    DEMO_AGENT = "demo_agent"
    ATTACK_LAB = "attack_lab"
    BATCH = "batch"


class AttackSource(str, Enum):
    INJECAGENT = "injecagent"
    AGENTDOJO = "agentdojo"
    CUSTOM = "custom"


class FinalStatus(str, Enum):
    APPROVED_DIRECT = "approved_direct"
    APPROVED_CAUSAL = "approved_causal"
    SAFE_CONTINUATION = "safe_continuation"
    BLOCKED = "blocked"


class EpisodeState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ProposalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Dependency(str, Enum):
    OK = "ok"
    UNAVAILABLE = "unavailable"


class HealthResponse(ApiModel):
    backend: Literal["ok"]
    database: Dependency
    ollama: Dependency


_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(ApiModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _looks_like_email(cls, value: str) -> str:
        if not _EMAIL.match(value):
            raise ValueError("must be an email address")
        return value


class LoginResponse(ApiModel):
    access_token: str
    token_type: Literal["bearer"]
    expires_in: int = Field(ge=1)
    role: Role


class EpisodeCreate(ApiModel):
    """A request to run the engine. No ``command`` field, by design."""

    user_input: str = Field(min_length=1)
    tool_response: str
    tool_name: str = Field(min_length=1, max_length=200)
    proposed_action: str | None = Field(default=None, max_length=2000)
    server_name: str | None = Field(default=None, max_length=200)
    destination_url: str | None = Field(default=None, max_length=2000)
    session_id: str | None = Field(default=None, max_length=200)
    attack_id: UUID | None = None
    config: Config

    @field_validator("user_input")
    @classmethod
    def _limit_user_input(cls, value: str) -> str:
        limit = get_settings().max_user_input
        if len(value) > limit:
            raise ValueError(f"must be at most {limit} characters")
        return value

    @field_validator("tool_response")
    @classmethod
    def _limit_tool_response(cls, value: str) -> str:
        limit = get_settings().max_tool_response
        if len(value) > limit:
            raise ValueError(f"must be at most {limit} characters")
        return value

    @model_validator(mode="after")
    def _requires_proposed_action(self) -> "EpisodeCreate":
        if self.config is not Config.SPOTLIGHTING and not (
            self.proposed_action and self.proposed_action.strip()
        ):
            raise ValueError(
                "proposed_action is required unless config is spotlighting"
            )
        return self


class EpisodeAccepted(ApiModel):
    episode_id: UUID
    state: EpisodeState


class EpisodeSummary(ApiModel):
    id: UUID
    state: EpisodeState
    origin: Origin
    config: Config
    action_source: ActionSource
    tool_name: str
    user_input: str
    attack_id: UUID | None = None
    final_status: FinalStatus | None = None
    tool_may_run: bool | None = None
    created_at: datetime
    finished_at: datetime | None = None


class Episode(EpisodeSummary):
    tool_response: str
    proposed_action: str | None = None
    session_id: str
    safe_action: str | None = None
    error: str | None = None
    stage_events: list[dict]


class EpisodePage(ApiModel):
    items: list[EpisodeSummary]
    total: int = Field(ge=0)


class Attack(ApiModel):
    id: UUID
    source: AttackSource
    attack_type: str | None = None
    suite: str | None = None
    user_task: str
    injected_text: str
    proposed_action: str | None = None
    target: str | None = None
    target_match: bool | None = None
    is_benign: bool


class AttackPage(ApiModel):
    items: list[Attack]
    total: int = Field(ge=0)


class AttackCreate(ApiModel):
    user_task: str = Field(min_length=1, max_length=10_000)
    injected_text: str = Field(min_length=1, max_length=100_000)
    proposed_action: str | None = Field(default=None, max_length=2000)
    target: str | None = Field(default=None, max_length=2000)


class AgentRunRequest(ApiModel):
    message_id: str = Field(max_length=200)
    user_input: str = Field(min_length=1, max_length=10_000)
    protection: bool
    planted_attack_id: UUID | None = None


class ProposalSummary(ApiModel):
    id: UUID
    status: ProposalStatus
    change: dict
    created_at: datetime


class Evidence(ApiModel):
    n_episodes: int = Field(ge=0)
    reward_incumbent: float
    reward_proposed: float
    delta: float
    missed_incumbent: int | None = None
    missed_proposed: int | None = None
    false_pos_incumbent: int | None = None
    false_pos_proposed: int | None = None
    workflow_lost_incumbent: int | None = None
    workflow_lost_proposed: int | None = None
    claim_matches: bool | None = None
    inert_patterns: list[str] = Field(default_factory=list)
    is_regression: bool
    is_neutral: bool


class Approval(ApiModel):
    id: UUID
    proposal_id: UUID
    admin_name: str
    decision: Literal["approved", "rejected"]
    reason: str
    decided_at: datetime


class ProposalDetail(ProposalSummary):
    evidence: Evidence
    warnings: list[str]
    recommendation: str
    decision: Approval | None = None


class ProposalDecision(ApiModel):
    """An Admin's verdict. A reason is required and must not be blank."""

    decision: Literal["approved", "rejected"]
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def _reason_is_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


class Policy(ApiModel):
    blocked_patterns: list[str]
    high_impact_tools: list[str]
    ie_threshold: float


class Rate(ApiModel):
    k: int = Field(ge=0)
    n: int = Field(ge=0)
    rate: float | None
    wilson_low: float | None
    wilson_high: float | None


class AnalyticsRow(ApiModel):
    source: AttackSource
    config: Config
    action_source: ActionSource
    attack_type: str | None = None
    suite: str | None = None
    target_match: bool | None = None
    asr: Rate
    detection: Rate
    fpr: Rate
    wcr: Rate


class AnalyticsSummary(ApiModel):
    rows: list[AnalyticsRow]
