"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraIcon, LoaderCircle, RefreshCw, ShieldCheck, Square, Wifi, WifiOff } from "lucide-react";
import { cameraWebSocketUrl, type IceServerConfig } from "@/services/cameraStreamingApi";

type MobileState = "opening" | "permission-required" | "connecting" | "preview" | "ready" | "live" | "stopped" | "disconnected" | "error";

const LABELS: Record<MobileState, string> = {
  opening: "Ouverture de la session…",
  "permission-required": "Autorisation caméra requise",
  connecting: "Connexion en cours…",
  preview: "Aperçu caméra — prêt à diffuser",
  ready: "Caméra prête",
  live: "Diffusion en direct",
  stopped: "Diffusion arrêtée",
  disconnected: "Connexion interrompue",
  error: "Une erreur est survenue",
};

export function MobileCameraBroadcaster({ sessionId }: { sessionId: string }) {
  const [state, setState] = useState<MobileState>("opening");
  const [error, setError] = useState<string | null>(null);
  const [facing, setFacing] = useState<"environment" | "user">("environment");
  const [viewerConnected, setViewerConnected] = useState(false);
  const [hasStream, setHasStream] = useState(false);
  const [iceServers, setIceServers] = useState<IceServerConfig[]>([]);
  const iceServersRef = useRef<IceServerConfig[]>([]);
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const peerRef = useRef<RTCPeerConnection | null>(null);
  const reconnectRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectAttemptRef = useRef(0);
  const openSocketRef = useRef<(token: string) => void>(() => undefined);
  const stoppedRef = useRef(false);
  const wantsStreamingRef = useRef(false);

  const signal = useCallback((value: object) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.send(JSON.stringify(value));
  }, []);

  const closePeer = useCallback(() => { peerRef.current?.close(); peerRef.current = null; }, []);

  const handleOffer = useCallback(async (sdp: RTCSessionDescriptionInit) => {
    const stream = streamRef.current;
    if (!stream) { signal({ type: "broadcaster-state", state: "permission-required" }); return; }
    closePeer();
    const pc = new RTCPeerConnection({ iceServers: iceServersRef.current });
    peerRef.current = pc;
    stream.getTracks().forEach((track) => pc.addTrack(track, stream));
    pc.onicecandidate = (event) => event.candidate && signal({ type: "ice-candidate", candidate: event.candidate.toJSON() });
    pc.ondatachannel = (event) => { event.channel.onmessage = (message) => event.channel.send(message.data); };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "connected") { setState("live"); signal({ type: "broadcaster-state", state: "live" }); }
      if (["failed", "disconnected"].includes(pc.connectionState)) setState("disconnected");
    };
    await pc.setRemoteDescription(sdp);
    const answer = await pc.createAnswer();
    await pc.setLocalDescription(answer);
    signal({ type: "answer", sdp: pc.localDescription });
  }, [closePeer, signal]);

  const openSocket = useCallback((token: string) => {
    const ws = new WebSocket(cameraWebSocketUrl(sessionId, "broadcaster", token));
    socketRef.current = ws;
    ws.onopen = () => { reconnectAttemptRef.current = 0; setError(null); };
    ws.onmessage = async (event) => {
      const message = JSON.parse(String(event.data)) as { type: string; [key: string]: unknown };
      if (message.type === "session-ready") {
        const servers = (message.iceServers ?? []) as IceServerConfig[];
        setIceServers(servers); iceServersRef.current = servers;
        setViewerConnected(Boolean(message.peerConnected));
        const nextState = streamRef.current ? (wantsStreamingRef.current ? "ready" : "preview") : "permission-required";
        signal({ type: "broadcaster-state", state: nextState });
        setState(nextState);
      }
      if (message.type === "peer-connected") { setViewerConnected(true); signal({ type: "broadcaster-state", state: streamRef.current ? (wantsStreamingRef.current ? "ready" : "preview") : "permission-required" }); }
      if (message.type === "peer-disconnected") { setViewerConnected(false); closePeer(); if (streamRef.current) setState("ready"); }
      if (message.type === "offer" && message.sdp) await handleOffer(message.sdp as RTCSessionDescriptionInit);
      if (message.type === "ice-candidate" && message.candidate && peerRef.current) await peerRef.current.addIceCandidate(message.candidate as RTCIceCandidateInit).catch(() => undefined);
      if (message.type === "error") setError(String(message.message ?? "Signalisation refusée"));
    };
    ws.onerror = () => setError("Impossible de joindre le serveur de signalisation.");
    ws.onclose = (event) => {
      if (stoppedRef.current) return;
      closePeer();
      setState("disconnected");
      if ([4401, 4404].includes(event.code)) { setError("Lien invalide ou session expirée. Générez un nouveau QR code."); return; }
      const delay = Math.min(8000, 750 * 2 ** reconnectAttemptRef.current++);
      reconnectRef.current = setTimeout(() => openSocketRef.current(token), delay);
    };
  }, [closePeer, handleOffer, sessionId, signal]);

  useEffect(() => { openSocketRef.current = openSocket; }, [openSocket]);

  useEffect(() => {
    const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
    if (!token) { queueMicrotask(() => { setState("error"); setError("Jeton de diffusion manquant."); }); return; }
    if (!window.isSecureContext) { queueMicrotask(() => { setState("error"); setError("La caméra mobile exige HTTPS (ou localhost pour un test sur le même appareil)."); }); return; }
    stoppedRef.current = false; openSocket(token);
    return () => {
      stoppedRef.current = true;
      if (reconnectRef.current) clearTimeout(reconnectRef.current);
      socketRef.current?.close(); peerRef.current?.close();
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, [openSocket]);

  const acquireCamera = useCallback(async (nextFacing = facing) => {
    setState("connecting"); setError(null); signal({ type: "broadcaster-state", state: "connecting" });
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: nextFacing }, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30, max: 30 } },
      });
      const previous = streamRef.current;
      streamRef.current = stream;
      setHasStream(true);
      if (videoRef.current) { videoRef.current.srcObject = stream; await videoRef.current.play(); }
      const newTrack = stream.getVideoTracks()[0];
      const sender = peerRef.current?.getSenders().find((item) => item.track?.kind === "video");
      if (sender && newTrack) await sender.replaceTrack(newTrack);
      previous?.getTracks().forEach((track) => track.stop());
      const nextState = wantsStreamingRef.current ? (peerRef.current?.connectionState === "connected" ? "live" : "ready") : "preview";
      setState(nextState);
      signal({ type: "broadcaster-state", state: wantsStreamingRef.current ? "ready" : "preview" });
    } catch (reason) {
      setState("error");
      const denied = reason instanceof DOMException && ["NotAllowedError", "SecurityError"].includes(reason.name);
      setError(denied ? "Accès caméra refusé. Autorisez la caméra dans les réglages du navigateur." : "La caméra arrière ne peut pas être ouverte.");
      signal({ type: "broadcaster-state", state: denied ? "permission-denied" : "camera-error" });
    }
  }, [facing, signal]);

  const switchCamera = async () => {
    const next = facing === "environment" ? "user" : "environment";
    setFacing(next); await acquireCamera(next);
  };

  const stop = () => {
    wantsStreamingRef.current = false;
    streamRef.current?.getTracks().forEach((track) => track.stop()); streamRef.current = null;
    setHasStream(false);
    if (videoRef.current) videoRef.current.srcObject = null;
    closePeer(); setState("stopped"); signal({ type: "broadcaster-state", state: "stopped" });
  };

  const beginStreaming = () => {
    wantsStreamingRef.current = true;
    setState("connecting");
    signal({ type: "broadcaster-state", state: "ready" });
  };

  const isStreaming = ["ready", "live", "connecting", "disconnected"].includes(state) && hasStream;
  return <main className="relative flex min-h-dvh flex-col overflow-hidden bg-[#030711] text-white">
    <div className="absolute inset-x-0 top-0 z-20 flex items-center justify-between bg-gradient-to-b from-black/80 to-transparent p-4 pb-10">
      <div><p className="font-mono text-[10px] uppercase tracking-[.22em] text-[#E5B84B]">Eclipsa field camera</p><p className="mt-1 flex items-center gap-2 text-sm font-medium"><span className={`h-2 w-2 rounded-full ${state === "live" ? "animate-pulse bg-red-500" : "bg-amber-400"}`} />{LABELS[state]}</p></div>
      <div className="flex items-center gap-1.5 rounded-full border border-white/10 bg-black/35 px-2.5 py-1.5 text-[10px] text-[#CBD5E1] backdrop-blur-md">{viewerConnected ? <Wifi className="h-3.5 w-3.5 text-[#4ADE80]" /> : <WifiOff className="h-3.5 w-3.5 text-[#FBBF24]" />}{viewerConnected ? "Poste connecté" : "En attente du poste"}</div>
    </div>

    <div className="relative flex min-h-dvh flex-1 items-center justify-center bg-black">
      <video ref={videoRef} autoPlay playsInline muted className="h-dvh w-full object-cover" />
      {!hasStream && <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-[radial-gradient(circle_at_center,rgba(56,189,248,.10),transparent_48%)] px-8 text-center"><div className="rounded-3xl border border-[#38BDF8]/20 bg-[#38BDF8]/10 p-5"><CameraIcon className="h-10 w-10 text-[#7DD3FC]" /></div><div><h1 className="text-xl font-semibold">Caméra mobile sécurisée</h1><p className="mt-2 max-w-sm text-sm leading-6 text-[#94A3B8]">Votre vidéo est envoyée directement au poste opérateur via WebRTC. Le serveur ne stocke pas le flux.</p></div>{state === "opening" && <LoaderCircle className="h-5 w-5 animate-spin text-[#38BDF8]" />}</div>}
    </div>

    {error && <div className="absolute inset-x-4 bottom-28 z-30 rounded-xl border border-red-400/20 bg-red-950/80 p-3 text-center text-xs text-red-200 backdrop-blur-md">{error}</div>}
    <div className="absolute inset-x-0 bottom-0 z-20 flex items-center justify-center gap-4 bg-gradient-to-t from-black/90 to-transparent p-5 pt-12">
      {hasStream && <button type="button" onClick={() => void switchCamera()} className="flex h-12 w-12 items-center justify-center rounded-full border border-white/15 bg-white/10 backdrop-blur-md" aria-label="Changer de caméra"><RefreshCw className="h-5 w-5" /></button>}
      {!hasStream ? <button type="button" onClick={() => void acquireCamera()} disabled={state === "opening" || state === "connecting"} className="flex min-w-48 items-center justify-center gap-2 rounded-full bg-[#E5B84B] px-6 py-3.5 text-sm font-bold text-[#10131A] shadow-[0_0_30px_rgba(229,184,75,.25)] disabled:opacity-50"><Camera className="h-5 w-5" />Autoriser la caméra</button> : !isStreaming ? <button type="button" onClick={beginStreaming} className="flex min-w-48 items-center justify-center gap-2 rounded-full bg-[#E5B84B] px-6 py-3.5 text-sm font-bold text-[#10131A]"><Camera className="h-5 w-5" />Démarrer la diffusion</button> : <button type="button" onClick={stop} className="flex min-w-40 items-center justify-center gap-2 rounded-full bg-red-500 px-6 py-3.5 text-sm font-bold text-white"><Square className="h-4 w-4 fill-current" />Arrêter</button>}
      {isStreaming && <div className="flex h-12 w-12 items-center justify-center rounded-full border border-white/15 bg-white/10"><ShieldCheck className="h-5 w-5 text-[#4ADE80]" /></div>}
    </div>
    <span className="sr-only">{iceServers.length} serveur(s) ICE configuré(s)</span>
  </main>;
}
