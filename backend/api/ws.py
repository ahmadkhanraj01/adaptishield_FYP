"""The live stage-event stream.

``WS /ws/episodes`` carries one message per stage as the engine runs, plus the
sign-in handshake and a periodic ping. The message shapes are defined once in
``backend/contracts/stage_event.schema.json``; this module only moves them.

The token travels in the first message instead of the query string, because URLs
end up in proxy logs. A socket that does not sign in within five seconds is
closed.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.auth import decode_access_token
from backend.errors import ApiError

logger = logging.getLogger("adaptishield.backend")

router = APIRouter()

AUTH_TIMEOUT_SECONDS = 5.0
POLICY_VIOLATION = 1008


async def _refuse(websocket: WebSocket, code: str, message: str) -> None:
    """Send the contract's error message, then close the socket."""
    await websocket.send_json({"type": "error", "code": code, "message": message})
    await websocket.close(code=POLICY_VIOLATION)


async def _await_auth(websocket: WebSocket) -> str | None:
    """Return the role from the first message, or ``None`` if it is not valid."""
    try:
        message: Any = await asyncio.wait_for(
            websocket.receive_json(), timeout=AUTH_TIMEOUT_SECONDS
        )
    except asyncio.TimeoutError:
        return None
    except (WebSocketDisconnect, json.JSONDecodeError, ValueError):
        return None

    if not isinstance(message, dict) or message.get("type") != "auth":
        return None
    token = message.get("token")
    if not isinstance(token, str) or not token:
        return None

    try:
        principal = decode_access_token(token)
    except ApiError:
        return None
    return principal.role.value


@router.websocket("/ws/episodes")
async def episodes_stream(websocket: WebSocket) -> None:
    await websocket.accept()

    role = await _await_auth(websocket)
    if role is None:
        await _refuse(
            websocket,
            "auth_failed",
            "Sign in with {'type': 'auth', 'token': ...} first.",
        )
        return

    await websocket.send_json({"type": "auth_ok", "role": role})

    hub = websocket.app.state.hub
    client = hub.connect(websocket, role)
    try:
        await hub.serve(client)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket client %s failed", role)
    finally:
        hub.disconnect(client)
