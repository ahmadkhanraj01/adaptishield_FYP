"""Recompute a 3D proposal's evidence and apply an approved change.

Two rules drive this module:

1. **Never trust the proposal's arithmetic.** A proposal arrives with its own
   ``mean_reward``. The server recomputes both the incumbent and the proposed
   policy from the labelled episode batch, using the same replay machinery the
   trainer used, and shows that number instead. The claim is kept only so the
   reviewer can see whether it disagrees.
2. **A change reaches the live engine only after an Admin decision.** Applying
   is the same ``AdaptiveThreatModel.apply_update(..., approved=True)`` seam the
   CLI uses; this module never decides on its own.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from layer5.governance import gather_evidence, recommendation, warnings_for

# The same batch ``python -m layer5.review`` recomputes against. Reading it is
# the point: a gate that cannot check a proposal must not review it.
DEFAULT_EPISODES = (
    Path(__file__).resolve().parents[2]
    / "evaluation"
    / "kaggle"
    / "dataset"
    / "episodes.jsonl"
)


class EvidenceUnavailable(Exception):
    """The labelled batch is missing, so the proposal cannot be checked."""


@dataclass(frozen=True)
class Review:
    """What the server computed for a reviewer, independent of the claim."""

    evidence: dict[str, Any]
    warnings: list[str]
    recommendation: str


def recompute(
    change: dict[str, Any],
    claimed_reward: float | None = None,
    episodes_path: str | Path | None = None,
) -> Review:
    """Recompute reward and warnings from the episode batch.

    ``change`` is the imported document without its ``mean_reward``; the claim
    is passed separately so it can be compared with the recomputation without
    being mistaken for evidence.
    """
    from evaluation.kaggle.grpo_env import RewardConfig, load_episodes

    path = Path(episodes_path or DEFAULT_EPISODES)
    if not path.exists():
        raise EvidenceUnavailable("the labelled episode batch is missing")
    episodes = load_episodes(str(path))

    proposal = dict(change)
    if claimed_reward is not None:
        proposal["mean_reward"] = claimed_reward

    ev = gather_evidence(proposal, episodes, RewardConfig(), str(path))
    warnings = warnings_for(proposal, ev)

    evidence = asdict(ev)
    # The contract's Evidence carries the comparison (`claim_matches`), never
    # the proposal's own number: the claim is not evidence.
    evidence.pop("claimed_reward", None)
    # `is_regression` / `is_neutral` are properties, not dataclass fields.
    evidence["is_regression"] = ev.is_regression
    evidence["is_neutral"] = ev.is_neutral

    return Review(
        evidence=evidence,
        warnings=warnings,
        recommendation=recommendation(ev, warnings),
    )


def apply_change(pipeline: Any, change: dict[str, Any]) -> bool:
    """Commit one approved change to a live pipeline.

    The engine's ``AdaptiveThreatModel`` owns the contract, so this reuses it
    rather than writing a second applier that could drift from it.
    """
    from layer2.security_sublayer.adaptive_threat_model import (
        AdaptiveThreatModel,
        ProposedUpdate,
    )

    update = ProposedUpdate(
        old_ie_threshold=float(change["old_ie_threshold"]),
        new_ie_threshold=float(change["new_ie_threshold"]),
        new_blocked_patterns=list(change.get("new_blocked_patterns") or []),
        new_high_impact_tools=list(change.get("new_high_impact_tools") or []),
        rationale=list(change.get("rationale") or []),
        mean_reward=float(change.get("mean_reward") or 0.0),
    )

    causal = getattr(pipeline, "causal_analyzer", None)
    resolution = float(getattr(causal, "ie_resolution", 0.5))
    model = AdaptiveThreatModel(ie_resolution=resolution)
    return model.apply_update(
        update,
        pipeline.policy_engine,
        pipeline.causal_analyzer,
        approved=True,
    )
