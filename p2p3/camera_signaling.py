from __future__ import annotations

import os
import secrets
import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel


Role = Literal["viewer", "broadcaster"]
ALLOWED_SIGNAL_TYPES = {
    "offer",
    "answer",
    "ice-candidate",
    "broadcaster-state",
    "request-offer",
}


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _ice_servers() -> list[dict[str, Any]]:
    servers: list[dict[str, Any]] = []
    stun_urls = [
        item.strip()
        for item in os.getenv(
            "P2P3_WEBRTC_STUN_URLS", "stun:stun.l.google.com:19302"
        ).split(",")
        if item.strip()
    ]
    if stun_urls:
        servers.append({"urls": stun_urls})

    turn_urls = [
        item.strip()
        for item in os.getenv("P2P3_WEBRTC_TURN_URLS", "").split(",")
        if item.strip()
    ]
    if turn_urls:
        servers.append(
            {
                "urls": turn_urls,
                "username": os.getenv("P2P3_WEBRTC_TURN_USERNAME", ""),
                "credential": os.getenv("P2P3_WEBRTC_TURN_CREDENTIAL", ""),
            }
        )
    return servers


@dataclass(slots=True)
class CameraSession:
    session_id: str
    viewer_token: str
    broadcaster_token: str
    created_at: datetime
    expires_at: datetime
    sockets: dict[Role, WebSocket] = field(default_factory=dict)

    def token_matches(self, role: Role, token: str) -> bool:
        expected = self.viewer_token if role == "viewer" else self.broadcaster_token
        return secrets.compare_digest(expected, token)


class CameraSessionResponse(BaseModel):
    session_id: str
    viewer_token: str
    broadcaster_token: str
    expires_at: datetime
    ice_servers: list[dict[str, Any]]


class CameraSessionManager:
    """Small single-process signaling registry; media never enters this class."""

    def __init__(self) -> None:
        self.sessions: dict[str, CameraSession] = {}

    def create(self) -> CameraSession:
        self.prune_expired()
        now = _utcnow()
        ttl = max(60, int(os.getenv("P2P3_CAMERA_SESSION_TTL_SECONDS", "600")))
        session = CameraSession(
            session_id=secrets.token_urlsafe(18),
            viewer_token=secrets.token_urlsafe(32),
            broadcaster_token=secrets.token_urlsafe(32),
            created_at=now,
            expires_at=now + timedelta(seconds=ttl),
        )
        self.sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> CameraSession:
        session = self.sessions.get(session_id)
        if session is None or session.expires_at <= _utcnow():
            if session is not None:
                self.sessions.pop(session_id, None)
            raise KeyError("Camera session not found or expired")
        return session

    def prune_expired(self) -> None:
        now = _utcnow()
        for session_id, session in list(self.sessions.items()):
            if session.expires_at <= now:
                self.sessions.pop(session_id, None)


def create_camera_router(manager: CameraSessionManager) -> APIRouter:
    router = APIRouter(prefix="/api/v1/camera", tags=["camera-streaming"])

    @router.post("/sessions", status_code=201, response_model=CameraSessionResponse)
    async def create_session() -> CameraSessionResponse:
        session = manager.create()
        return CameraSessionResponse(
            session_id=session.session_id,
            viewer_token=session.viewer_token,
            broadcaster_token=session.broadcaster_token,
            expires_at=session.expires_at,
            ice_servers=_ice_servers(),
        )

    @router.delete("/sessions/{session_id}", status_code=204)
    async def delete_session(
        session_id: str, authorization: str | None = Header(default=None)
    ) -> None:
        session = manager.get(session_id)
        token = authorization.removeprefix("Bearer ") if authorization else ""
        if not session.token_matches("viewer", token):
            raise HTTPException(status_code=401, detail="Invalid camera session token")
        manager.sessions.pop(session_id, None)
        for socket in list(session.sockets.values()):
            try:
                await socket.close(code=4000, reason="Session closed by operator")
            except RuntimeError:
                pass

    @router.websocket("/ws/{session_id}")
    async def camera_socket(
        websocket: WebSocket,
        session_id: str,
        role: Role = Query(...),
        token: str = Query(...),
    ) -> None:
        try:
            session = manager.get(session_id)
        except KeyError:
            await websocket.close(code=4404, reason="Session not found or expired")
            return
        if not session.token_matches(role, token):
            await websocket.close(code=4401, reason="Invalid camera session token")
            return

        allowed_origins = {
            item.strip()
            for item in os.getenv("P2P3_CAMERA_ALLOWED_ORIGINS", "*").split(",")
            if item.strip()
        }
        origin = websocket.headers.get("origin")
        if "*" not in allowed_origins and origin not in allowed_origins:
            await websocket.close(code=4403, reason="Origin is not allowed")
            return

        previous = session.sockets.get(role)
        if previous is not None:
            try:
                await previous.close(code=4001, reason="Replaced by a newer connection")
            except RuntimeError:
                pass

        await websocket.accept()
        session.sockets[role] = websocket
        peer_role: Role = "broadcaster" if role == "viewer" else "viewer"
        await websocket.send_json(
            {
                "type": "session-ready",
                "role": role,
                "expiresAt": session.expires_at.isoformat(),
                "iceServers": _ice_servers(),
                "peerConnected": peer_role in session.sockets,
            }
        )
        peer = session.sockets.get(peer_role)
        if peer is not None:
            await peer.send_json({"type": "peer-connected", "role": role})

        try:
            while True:
                remaining = (session.expires_at - _utcnow()).total_seconds()
                if remaining <= 0:
                    await websocket.close(code=4404, reason="Session expired")
                    break
                message = await asyncio.wait_for(websocket.receive_json(), timeout=remaining)
                if not isinstance(message, dict) or message.get("type") not in ALLOWED_SIGNAL_TYPES:
                    await websocket.send_json({"type": "error", "message": "Unsupported signaling message"})
                    continue
                if len(str(message)) > 131_072:
                    await websocket.send_json({"type": "error", "message": "Signaling message is too large"})
                    continue
                peer = session.sockets.get(peer_role)
                if peer is None:
                    await websocket.send_json({"type": "peer-unavailable", "role": peer_role})
                    continue
                await peer.send_json(message | {"from": role})
        except TimeoutError:
            try:
                await websocket.close(code=4404, reason="Session expired")
            except RuntimeError:
                pass
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            if session.sockets.get(role) is websocket:
                session.sockets.pop(role, None)
                peer = session.sockets.get(peer_role)
                if peer is not None:
                    try:
                        await peer.send_json({"type": "peer-disconnected", "role": role})
                    except RuntimeError:
                        pass

    return router
