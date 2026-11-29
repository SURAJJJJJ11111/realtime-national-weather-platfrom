"""
WebSocket endpoints — Phase 7.

Provides real-time push to connected browser clients:
  WS /ws/events  – new verified weather events
  WS /ws/alerts  – new high-severity alerts

Connection manager keeps track of active sockets so the backend can
broadcast when the Kafka consumer verifies a new event.
"""
import logging
import json
from typing import Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Connection manager ────────────────────────────────────────────────────────

class ConnectionManager:
    """Thread-safe (asyncio) manager for WebSocket connections."""

    def __init__(self):
        self._event_clients: Set[WebSocket] = set()
        self._alert_clients: Set[WebSocket] = set()

    async def connect_events(self, ws: WebSocket) -> None:
        await ws.accept()
        self._event_clients.add(ws)
        logger.info("WS /events client connected. Total: %d", len(self._event_clients))

    async def disconnect_events(self, ws: WebSocket) -> None:
        self._event_clients.discard(ws)
        logger.info("WS /events client disconnected. Total: %d", len(self._event_clients))

    async def connect_alerts(self, ws: WebSocket) -> None:
        await ws.accept()
        self._alert_clients.add(ws)
        logger.info("WS /alerts client connected. Total: %d", len(self._alert_clients))

    async def disconnect_alerts(self, ws: WebSocket) -> None:
        self._alert_clients.discard(ws)
        logger.info("WS /alerts client disconnected. Total: %d", len(self._alert_clients))

    async def broadcast_event(self, payload: dict) -> None:
        """Push a new verified event to all connected dashboard clients."""
        dead: Set[WebSocket] = set()
        message = json.dumps({"type": "new_event", "data": payload})
        for ws in list(self._event_clients):
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        self._event_clients -= dead

    async def broadcast_alert(self, payload: dict) -> None:
        """Push a new alert to all connected dashboard clients."""
        dead: Set[WebSocket] = set()
        message = json.dumps({"type": "new_alert", "data": payload})
        for ws in list(self._alert_clients):
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        self._alert_clients -= dead

    @property
    def event_client_count(self) -> int:
        return len(self._event_clients)

    @property
    def alert_client_count(self) -> int:
        return len(self._alert_clients)


# Global manager instance — imported by Kafka consumers to broadcast
manager = ConnectionManager()


# ── WebSocket route handlers ───────────────────────────────────────────────────

@router.websocket("/events")
async def ws_events(websocket: WebSocket):
    """
    Real-time feed of verified weather events.
    Clients receive JSON messages of shape:
      { "type": "new_event", "data": { ...WeatherEvent fields... } }
    """
    await manager.connect_events(websocket)
    try:
        # Keep the connection alive; server will push messages via broadcast_event()
        while True:
            # Heartbeat: client may send any text to keep the connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect_events(websocket)


@router.websocket("/alerts")
async def ws_alerts(websocket: WebSocket):
    """
    Real-time feed of new high-severity weather alerts.
    Clients receive JSON messages of shape:
      { "type": "new_alert", "data": { ...Alert fields... } }
    """
    await manager.connect_alerts(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect_alerts(websocket)
