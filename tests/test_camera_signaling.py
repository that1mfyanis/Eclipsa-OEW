from fastapi.testclient import TestClient

from p2p3.api import create_app


def test_camera_session_tokens_and_signaling_relay(settings):
    client = TestClient(create_app(settings))
    created = client.post("/api/v1/camera/sessions")
    assert created.status_code == 201
    session = created.json()
    assert session["viewer_token"] != session["broadcaster_token"]
    assert session["ice_servers"]

    viewer_path = (
        f"/api/v1/camera/ws/{session['session_id']}"
        f"?role=viewer&token={session['viewer_token']}"
    )
    broadcaster_path = (
        f"/api/v1/camera/ws/{session['session_id']}"
        f"?role=broadcaster&token={session['broadcaster_token']}"
    )
    with client.websocket_connect(viewer_path) as viewer:
        assert viewer.receive_json()["type"] == "session-ready"
        with client.websocket_connect(broadcaster_path) as broadcaster:
            assert broadcaster.receive_json()["type"] == "session-ready"
            assert viewer.receive_json() == {"type": "peer-connected", "role": "broadcaster"}

            offer = {"type": "offer", "sdp": {"type": "offer", "sdp": "test-sdp"}}
            viewer.send_json(offer)
            assert broadcaster.receive_json() == offer | {"from": "viewer"}

            broadcaster.send_json({"type": "broadcaster-state", "state": "ready"})
            assert viewer.receive_json() == {
                "type": "broadcaster-state",
                "state": "ready",
                "from": "broadcaster",
            }

    unauthorized = client.delete(
        f"/api/v1/camera/sessions/{session['session_id']}",
        headers={"Authorization": "Bearer wrong"},
    )
    assert unauthorized.status_code == 401
    closed = client.delete(
        f"/api/v1/camera/sessions/{session['session_id']}",
        headers={"Authorization": f"Bearer {session['viewer_token']}"},
    )
    assert closed.status_code == 204
