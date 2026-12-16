"""The Layer 5 human gate over HTTP.

An Admin reads a proposal whose evidence the **server** recomputed, and records
a decision with a reason. The decision is one transaction: the approval row
(including the evidence and warnings the Admin actually saw) and the proposal's
new status. A second decision is a 409, never a silent overwrite.

Nothing here applies a change by itself. On approval, the engine service is
asked to run ``AdaptiveThreatModel.apply_update(..., approved=True)`` on its
worker thread, so no engine request is mutated underneath a running pipeline.
"""
from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth import Principal, require_role
from backend.db.models import Approval as ApprovalRow
from backend.db.models import Proposal as ProposalRow
from backend.db.models import User
from backend.db.session import get_db
from backend.errors import ApiError
from backend.schemas import (
    Approval,
    Evidence,
    Policy,
    ProposalDecision,
    ProposalDetail,
    ProposalStatus,
    ProposalSummary,
)
from backend.services.governance import EvidenceUnavailable, Review, recompute

logger = logging.getLogger("adaptishield.backend")

router = APIRouter(prefix="/api/proposals", tags=["Proposals"])

ADMIN_ONLY = require_role("admin")


def _review(proposal: ProposalRow) -> Review:
    try:
        return recompute(proposal.change, proposal.claimed_reward)
    except EvidenceUnavailable:
        logger.warning("Evidence batch unavailable; refusing to review")
        raise ApiError(
            503,
            "unavailable",
            "The evidence batch is unavailable, so this proposal cannot be checked.",
        ) from None


def _approval(admin_name: str, row: ApprovalRow) -> Approval:
    return Approval(
        id=row.id,
        proposal_id=row.proposal_id,
        admin_name=admin_name,
        decision=row.decision,
        reason=row.reason,
        decided_at=row.decided_at,
    )


def _decision_for(db: Session, proposal_id: UUID) -> Approval | None:
    found = db.execute(
        select(ApprovalRow, User.name)
        .join(User, User.id == ApprovalRow.admin_id)
        .where(ApprovalRow.proposal_id == proposal_id)
    ).first()
    if found is None:
        return None
    row, admin_name = found
    return _approval(admin_name, row)


def _detail(db: Session, proposal: ProposalRow) -> ProposalDetail:
    review = _review(proposal)
    return ProposalDetail(
        id=proposal.id,
        status=proposal.status,
        change=proposal.change,
        created_at=proposal.created_at,
        evidence=Evidence(**review.evidence),
        warnings=review.warnings,
        recommendation=review.recommendation,
        decision=_decision_for(db, proposal.id),
    )


@router.get(
    "",
    response_model=list[ProposalSummary],
    operation_id="listProposals",
    summary="Pending and past configuration proposals",
    dependencies=[Depends(ADMIN_ONLY)],
)
def list_proposals(
    status: ProposalStatus | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ProposalSummary]:
    query = select(ProposalRow)
    if status is not None:
        query = query.where(ProposalRow.status == status.value)
    rows = db.scalars(
        query.order_by(ProposalRow.created_at.desc(), ProposalRow.id.desc())
    ).all()
    return [ProposalSummary.model_validate(row) for row in rows]


@router.get(
    "/{id}",
    response_model=ProposalDetail,
    operation_id="getProposal",
    summary="One proposal with evidence recomputed by the server",
    dependencies=[Depends(ADMIN_ONLY)],
)
def get_proposal(id: UUID, db: Session = Depends(get_db)) -> ProposalDetail:
    proposal = db.get(ProposalRow, id)
    if proposal is None:
        raise ApiError(404, "not_found", "No such proposal.")
    return _detail(db, proposal)


@router.post(
    "/{id}/decision",
    status_code=201,
    response_model=Approval,
    operation_id="decideProposal",
    summary="Approve or reject a proposal, with a required reason",
)
def decide_proposal(
    id: UUID,
    payload: ProposalDecision,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(ADMIN_ONLY),
) -> Approval:
    proposal = db.get(ProposalRow, id)
    if proposal is None:
        raise ApiError(404, "not_found", "No such proposal.")
    if proposal.status != "pending":
        raise ApiError(409, "conflict", "This proposal has already been decided.")

    # Recompute here rather than reading a stored copy: the evidence the Admin
    # approves must be the evidence this server can still reproduce.
    review = _review(proposal)

    row = ApprovalRow(
        proposal_id=proposal.id,
        admin_id=principal.id,
        decision=payload.decision,
        reason=payload.reason,
        evidence=review.evidence,
        warnings=review.warnings,
    )
    proposal.status = payload.decision
    try:
        db.add(row)
        db.commit()
    except IntegrityError:
        # Two Admins decided at once; the unique proposal_id is the arbiter.
        db.rollback()
        raise ApiError(
            409, "conflict", "This proposal has already been decided."
        ) from None
    except Exception:
        db.rollback()
        raise

    db.refresh(row)
    if payload.decision == "approved":
        request.app.state.engine.apply_approved(proposal.id, proposal.change)

    return _approval(principal.name, row)
