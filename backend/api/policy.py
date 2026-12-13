"""The live policy the engine is actually enforcing.

This is a read of the full setup after every approved proposal has been applied,
not a copy of the source defaults. Analysts and Admins may inspect it; Testers
may not.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from backend.auth import Principal, require_role
from backend.schemas import Policy

router = APIRouter(tags=["Policy"])


@router.get(
    "/api/policy",
    response_model=Policy,
    operation_id="getPolicy",
    summary="Current blocked patterns, high-impact tools and thresholds",
)
def get_policy(
    request: Request,
    principal: Principal = Depends(require_role("analyst", "admin")),
) -> Policy:
    snapshot = request.app.state.engine.policy_snapshot()
    return Policy(**snapshot)
