export interface IceServerConfig {
  urls: string | string[];
  username?: string;
  credential?: string;
}

export interface CameraSession {
  session_id: string;
  viewer_token: string;
  broadcaster_token: string;
  expires_at: string;
  ice_servers: IceServerConfig[];
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "/backend";

export async function createCameraSession(): Promise<CameraSession> {
  const response = await fetch(`${API_BASE}/api/v1/camera/sessions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  if (!response.ok) throw new Error(`Création de session impossible (${response.status})`);
  return (await response.json()) as CameraSession;
}

export async function closeCameraSession(session: CameraSession): Promise<void> {
  const response = await fetch(`${API_BASE}/api/v1/camera/sessions/${session.session_id}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${session.viewer_token}` },
  });
  if (!response.ok && response.status !== 404) {
    throw new Error(`Fermeture de session impossible (${response.status})`);
  }
}

export function cameraWebSocketUrl(
  sessionId: string,
  role: "viewer" | "broadcaster",
  token: string
): string {
  const explicit = process.env.NEXT_PUBLIC_CAMERA_SIGNALING_URL?.replace(/\/$/, "");
  let base: string;
  if (explicit) {
    base = explicit.replace(/^http/, "ws");
  } else if (typeof window !== "undefined" && window.location.port === "3000") {
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    base = `${scheme}://${window.location.hostname}:8000`;
  } else if (typeof window !== "undefined") {
    base = `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}${API_BASE}`;
  } else {
    base = "ws://127.0.0.1:8000";
  }
  const query = new URLSearchParams({ role, token });
  return `${base}/api/v1/camera/ws/${encodeURIComponent(sessionId)}?${query}`;
}

export function broadcasterUrl(session: CameraSession): string {
  const configured = process.env.NEXT_PUBLIC_CAMERA_PUBLIC_URL?.replace(/\/$/, "");
  const origin = configured || (typeof window !== "undefined" ? window.location.origin : "");
  return `${origin}/camera/broadcast/${encodeURIComponent(session.session_id)}#token=${encodeURIComponent(session.broadcaster_token)}`;
}
