"""WebSocket fan-out for live stage events.

One queue per client, not one shared queue: a slow browser must not hold up the
engine or the other viewers. The queue is bounded, and a client that cannot keep
up is told ``too_slow`` and disconnected; it then reloads the episode through
REST, which is why every event is saved before it is published.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger("adaptishield.backend")

CLIENT_QUEUE_SIZE = 256
PING_INTERVAL_SECONDS = 30.0

# Sentinels inside a client's queue. They never leave the process.
_OVERFLOW = object()
_PING = object()


class Client:
    def __init__(self, websocket: Any, role: str, queue_size: int) -> None:
        self.websocket = websocket
        self.role = role
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=queue_size)
        self.overflowed = False


class Hub:
    def __init__(
        self,
        queue_size: int = CLIENT_QUEUE_SIZE,
        ping_interval: float = PING_INTERVAL_SECONDS,
    ) -> None:
        self.queue_size = queue_size
        self.ping_interval = ping_interval
        self._clients: set[Client] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the loop the WebSocket handlers run on."""
        self._loop = loop

    def connect(self, websocket: Any, role: str) -> Client:
        client = Client(websocket, role, self.queue_size)
        self._clients.add(client)
        return client

    def disconnect(self, client: Client) -> None:
        self._clients.discard(client)

    @property
    def client_count(self) -> int:
        return len(self._clients)

    def publish(self, event: dict[str, Any]) -> None:
        """Queue one event for every viewer. Runs on the event loop."""
        for client in list(self._clients):
            if client.overflowed:
                continue
            try:
                client.queue.put_nowait(event)
            except asyncio.QueueFull:
                client.overflowed = True
                # Drop what is already waiting and leave only the error. The
                # client is going to reload the episode via REST anyway.
                while not client.queue.empty():
                    try:
                        client.queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                try:
                    client.queue.put_nowait(_OVERFLOW)
                except asyncio.QueueFull:
                    logger.warning("Could not signal a slow WebSocket client")

    def publish_threadsafe(self, event: dict[str, Any]) -> None:
        """Called from the engine's worker thread."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        loop.call_soon_threadsafe(self.publish, event)

    async def serve(self, client: Client) -> None:
        """Send events until the client leaves, overflows, or the socket fails."""
        while True:
            try:
                message = await asyncio.wait_for(
                    client.queue.get(), timeout=self.ping_interval
                )
            except asyncio.TimeoutError:
                await client.websocket.send_json({"type": "ping"})
                continue

            if message is _OVERFLOW:
                await client.websocket.send_json(
                    {
                        "type": "error",
                        "code": "too_slow",
                        "message": (
                            "This client fell behind; reconnect and reload "
                            "the episode."
                        ),
                    }
                )
                await client.websocket.close(code=1008)
                return

            await client.websocket.send_json(message)
