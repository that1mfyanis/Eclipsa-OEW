"use client";

import Image from "next/image";
import { useCallback, useEffect, useRef, useState } from "react";
import { Expand, Link2, Radio, Smartphone, Unplug } from "lucide-react";
import { cn, formatFlightDuration } from "@/lib/utils";
import type { LatLon } from "@/types/wildfire";
import {
  broadcasterUrl,
  cameraWebSocketUrl,
  closeCameraSession,
  createCameraSession,
  type CameraSession,
} from "@/services/cameraStreamingApi";
import { MobileCameraConnectModal } from "./MobileCameraConnectModal";

type ViewerState = "idle" | "waiting" | "phone-connected" | "permission" | "connecting" | "live" | "interrupted" | "disconnected" | "error";

const LABELS: Record<ViewerState, string> = {
  idle: "Source simulée",
  waiting: "En attente du téléphone…",
  "phone-connected": "Téléphone connecté",
  permission: "Autorisation caméra requise",
  connecting: "Connexion vidéo…",
  live: "LIVE",
  interrupted: "Flux interrompu — reconnexion…",
  disconnected: "Téléphone déconnecté",
  error: "Erreur de connexion",
};

interface Props {
  isPlaying: boolean;
  missionPhase: string;
  altM: number | null;
  speedKmh: number | null;
  dronePosition: LatLon | null;
  flightElapsedSec?: number;
  totalFlightSec?: number;
}

export function CameraStreamPanel({ isPlaying, missionPhase, altM, speedKmh, dronePosition, flightElapsedSec, totalFlightSec }: Props) {
  const [source, setSource] = useState<"simulated" | "phone">("simulated");
  const [cameraMode, setCameraMode] = useState<"OPTICAL" | "IR">("OPTICAL");
  const [session, setSession] = useState<CameraSession | null>(null);
  const sessionRef = useRef<CameraSession | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [viewerState, setViewerState] = useState<ViewerState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [fps, setFps] = useState<number | null>(null);
  const [resolution, setResolution] = useState("—");
  const [latency, setLatency] = useState<number | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const peerRef = useRef<RTCPeerConnection | null>(null);
  const dataChannelRef = useRef<RTCDataChannel | null>(null);
  const reconnectRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectAttemptRef = useRef(0);
  const openViewerSocketRef = useRef<(activeSession: CameraSession) => void>(() => undefined);
  const closedByUserRef = useRef(false);
  const statsRef = useRef<{ frames: number; at: number } | null>(null);

  const destroyPeer = useCallback(() => {
    dataChannelRef.current?.close();
    dataChannelRef.current = null;
    peerRef.current?.close();
    peerRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setFps(null); setLatency(null); setResolution("—"); statsRef.current = null;
  }, []);

  const sendSignal = useCallback((value: object) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.send(JSON.stringify(value));
  }, []);

  const startOffer = useCallback(async (activeSession: CameraSession) => {
    destroyPeer();
    const pc = new RTCPeerConnection({ iceServers: activeSession.ice_servers });
    peerRef.current = pc;
    pc.onicecandidate = (event) => event.candidate && sendSignal({ type: "ice-candidate", candidate: event.candidate.toJSON() });
    pc.ontrack = (event) => {
      if (videoRef.current) {
        videoRef.current.srcObject = event.streams[0] ?? new MediaStream([event.track]);
        void videoRef.current.play().catch(() => undefined);
      }
      setSource("phone"); setViewerState("live"); setModalOpen(false); setError(null);
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "connected") setViewerState("live");
      if (["disconnected", "failed"].includes(pc.connectionState)) setViewerState("interrupted");
    };
    const channel = pc.createDataChannel("eclipsa-telemetry");
    dataChannelRef.current = channel;
    channel.onmessage = (event) => {
      const sentAt = Number(event.data);
      if (Number.isFinite(sentAt)) setLatency(Math.max(0, Math.round(performance.now() - sentAt)));
    };
    setViewerState("connecting");
    const offer = await pc.createOffer({ offerToReceiveVideo: true, offerToReceiveAudio: true });
    await pc.setLocalDescription(offer);
    sendSignal({ type: "offer", sdp: pc.localDescription });
  }, [destroyPeer, sendSignal]);

  const openViewerSocket = useCallback((activeSession: CameraSession) => {
    socketRef.current?.close();
    const ws = new WebSocket(cameraWebSocketUrl(activeSession.session_id, "viewer", activeSession.viewer_token));
    socketRef.current = ws;
    ws.onopen = () => { reconnectAttemptRef.current = 0; setViewerState((value) => value === "interrupted" ? "waiting" : value); };
    ws.onmessage = async (event) => {
      const message = JSON.parse(String(event.data)) as { type: string; [key: string]: unknown };
      if (message.type === "peer-connected") setViewerState("phone-connected");
      if (message.type === "peer-disconnected") { destroyPeer(); setViewerState("disconnected"); }
      if (message.type === "broadcaster-state") {
        const state = String(message.state);
        if (state === "permission-required") setViewerState("permission");
        if (state === "connecting") setViewerState("connecting");
        if (state === "preview") setViewerState("phone-connected");
        if (state === "ready") await startOffer(activeSession);
        if (state === "stopped") { destroyPeer(); setViewerState("phone-connected"); }
        if (state === "permission-denied") { setViewerState("error"); setError("Le téléphone a refusé l’accès à la caméra."); }
      }
      if (message.type === "answer" && message.sdp && peerRef.current) await peerRef.current.setRemoteDescription(message.sdp as RTCSessionDescriptionInit);
      if (message.type === "ice-candidate" && message.candidate && peerRef.current) await peerRef.current.addIceCandidate(message.candidate as RTCIceCandidateInit).catch(() => undefined);
      if (message.type === "error") setError(String(message.message ?? "Erreur de signalisation"));
    };
    ws.onerror = () => setError("Le serveur de signalisation est inaccessible.");
    ws.onclose = () => {
      if (closedByUserRef.current || sessionRef.current?.session_id !== activeSession.session_id) return;
      destroyPeer();
      setViewerState("interrupted");
      const delay = Math.min(8000, 750 * 2 ** reconnectAttemptRef.current++);
      reconnectRef.current = setTimeout(() => openViewerSocketRef.current(activeSession), delay);
    };
  }, [destroyPeer, startOffer]);

  useEffect(() => { openViewerSocketRef.current = openViewerSocket; }, [openViewerSocket]);

  const connectPhone = useCallback(async () => {
    setError(null); setModalOpen(true); setViewerState("waiting"); closedByUserRef.current = false;
    try {
      const created = await createCameraSession();
      setSession(created); sessionRef.current = created; openViewerSocket(created);
    } catch (reason) {
      setViewerState("error"); setError(reason instanceof Error ? reason.message : "Session impossible");
    }
  }, [openViewerSocket]);

  const disconnect = useCallback(async () => {
    closedByUserRef.current = true;
    if (reconnectRef.current) clearTimeout(reconnectRef.current);
    socketRef.current?.close(); socketRef.current = null; destroyPeer();
    const active = sessionRef.current; sessionRef.current = null; setSession(null);
    setModalOpen(false); setSource("simulated"); setViewerState("idle"); setError(null);
    if (active) await closeCameraSession(active).catch(() => undefined);
  }, [destroyPeer]);

  useEffect(() => () => {
    closedByUserRef.current = true;
    if (reconnectRef.current) clearTimeout(reconnectRef.current);
    socketRef.current?.close(); peerRef.current?.close();
  }, []);

  useEffect(() => {
    if (viewerState !== "live") return;
    const timer = window.setInterval(async () => {
      if (dataChannelRef.current?.readyState === "open") dataChannelRef.current.send(String(performance.now()));
      const pc = peerRef.current; if (!pc) return;
      const stats = await pc.getStats();
      stats.forEach((report) => {
        if (report.type === "inbound-rtp" && report.kind === "video") {
          const now = performance.now(); const frames = Number(report.framesDecoded ?? 0); const before = statsRef.current;
          if (before) setFps(Math.round(((frames - before.frames) * 1000) / (now - before.at)));
          statsRef.current = { frames, at: now };
        }
      });
      const video = videoRef.current;
      if (video?.videoWidth) setResolution(`${video.videoWidth}×${video.videoHeight}`);
    }, 1000);
    return () => clearInterval(timer);
  }, [viewerState]);

  const phoneUrl = session ? broadcasterUrl(session) : "";
  const live = source === "phone" && viewerState === "live";

  return <div className="space-y-1.5">
    <div className="font-light flex items-center justify-between font-mono text-[10px] text-white">
      <span className="uppercase tracking-wider">Flux caméra drone</span>
      <div className="flex items-center gap-1 rounded-md border border-[#E5B84B]/20 bg-[#050814]/60 p-0.5 text-[9px]">
        <button type="button" onClick={() => setSource("simulated")} className={cn("rounded px-1.5 py-0.5", source === "simulated" ? "bg-[#E5B84B]/25 text-[#F6D583]" : "font-light text-white")}>SIMULÉ</button>
        <button type="button" onClick={() => session ? setSource("phone") : void connectPhone()} className={cn("rounded px-1.5 py-0.5", source === "phone" ? "bg-[#38BDF8]/20 text-[#7DD3FC]" : "font-light text-white")}>TÉLÉPHONE</button>
      </div>
    </div>

    <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-[#E5B84B]/25 bg-[#04060E]">
      {source === "simulated" ? <>
        <div className={cn("relative h-full w-full transition-all", isPlaying && "drone-feed-live")} style={cameraMode === "IR" ? { filter: "sepia(.85) hue-rotate(-28deg) contrast(1.38) saturate(2.1)" } : undefined}>
          <Image src="/images/drone-thermal-feed.jpg" alt="Vue aérienne caméra drone simulée" fill sizes="290px" className="object-cover" />
        </div>
        <div className="absolute right-2 top-2 flex rounded bg-[#04060E]/75 p-0.5 font-mono text-[8px]">{(["OPTICAL", "IR"] as const).map((mode) => <button key={mode} onClick={() => setCameraMode(mode)} className={cn("rounded px-1.5 py-0.5", cameraMode === mode ? "bg-[#E5B84B]/25 text-[#F6D583]" : "font-light text-white")}>{mode}</button>)}</div>
      </> : <>
        <video ref={videoRef} autoPlay playsInline muted className="h-full w-full bg-black object-cover" />
        {!live && <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-[#04060E]"><Smartphone className="h-7 w-7 text-[#38BDF8]" /><span className="font-normal px-4 text-center font-mono text-[10px] text-white">{LABELS[viewerState]}</span>{!session && <button onClick={() => void connectPhone()} className="rounded-lg bg-[#38BDF8]/15 px-3 py-1.5 text-[10px] text-[#7DD3FC]">Connecter un téléphone</button>}</div>}
      </>}
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#04060E]/70 via-transparent to-[#04060E]/35" />
      <div className="font-medium pointer-events-none absolute left-2 top-2 flex items-center gap-1.5 rounded border border-[#EF4444]/85 bg-[#04060E]/80 px-2 py-0.5 font-mono text-[9px] text-white shadow-[0_0_8px_rgba(239,68,68,0.28)]"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#EF4444]" />{live ? "PHONE • LIVE" : source === "simulated" && isPlaying ? "REC • SIMULÉ" : "DIRECT"}</div>
      {source === "simulated" && <div className="font-normal pointer-events-none absolute bottom-1.5 left-2 right-2 flex justify-between font-mono text-[9px] text-white"><span>{dronePosition ? `${dronePosition[0].toFixed(3)}°, ${dronePosition[1].toFixed(3)}°` : "Position inconnue"}{flightElapsedSec !== undefined ? ` • T+${formatFlightDuration(flightElapsedSec)}${totalFlightSec ? `/${formatFlightDuration(totalFlightSec)}` : ""}` : ""}</span><span className="text-[#4ADE80]">ALT AMSL {altM ?? "—"} m • {speedKmh ?? "—"} km/h • {missionPhase}</span></div>}
      {live && <button type="button" onClick={() => void videoRef.current?.requestFullscreen()} className="absolute bottom-2 right-2 rounded-md bg-black/60 p-1.5 text-white" aria-label="Plein écran"><Expand className="h-3.5 w-3.5" /></button>}
    </div>

    {source === "phone" && <div className="font-light flex items-center justify-between rounded-lg border border-white/5 bg-[#050814]/55 px-2 py-1.5 font-mono text-[9px] text-white">
      <span className={cn("flex items-center gap-1", live ? "text-[#4ADE80]" : "text-[#FBBF24]")}><Radio className="h-3 w-3" />{LABELS[viewerState]}</span>
      <span>{fps ?? "—"} FPS • {resolution} • {latency ?? "—"} ms</span>
      {session && <button type="button" onClick={() => void disconnect()} className="text-[#FCA5A5]" title="Déconnecter"><Unplug className="h-3.5 w-3.5" /></button>}
    </div>}
    {source === "simulated" && !session && <button type="button" onClick={() => void connectPhone()} className="flex w-full items-center justify-center gap-2 rounded-lg border border-[#38BDF8]/20 bg-[#38BDF8]/8 py-2 font-mono text-[10px] text-[#7DD3FC] hover:bg-[#38BDF8]/15"><Link2 className="h-3.5 w-3.5" />Connecter un téléphone</button>}

    <MobileCameraConnectModal open={modalOpen} session={session} phoneUrl={phoneUrl} stateLabel={LABELS[viewerState]} error={error} onClose={() => setModalOpen(false)} onCancel={() => void disconnect()} />
  </div>;
}
