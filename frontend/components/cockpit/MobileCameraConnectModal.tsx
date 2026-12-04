"use client";

import { useState } from "react";
import { Check, Copy, LoaderCircle, Smartphone, X } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import type { CameraSession } from "@/services/cameraStreamingApi";

interface Props {
  open: boolean;
  session: CameraSession | null;
  phoneUrl: string;
  stateLabel: string;
  error: string | null;
  onClose: () => void;
  onCancel: () => void;
}

export function MobileCameraConnectModal({ open, session, phoneUrl, stateLabel, error, onClose, onCancel }: Props) {
  const [copied, setCopied] = useState(false);
  if (!open) return null;

  const localOnly = /\/\/(localhost|127\.0\.0\.1)(:|\/)/.test(phoneUrl);
  return (
    <div className="fixed inset-0 z-[2000] flex items-center justify-center bg-[#02040B]/80 p-4 backdrop-blur-md" role="dialog" aria-modal="true" aria-labelledby="phone-camera-title">
      <div className="relative w-full max-w-md overflow-hidden rounded-2xl border border-[#E5B84B]/25 bg-[#080D1A]/95 p-6 shadow-[0_28px_90px_rgba(0,0,0,.65)]">
        <div className="pointer-events-none absolute -right-20 -top-24 h-52 w-52 rounded-full bg-[#38BDF8]/10 blur-3xl" />
        <button type="button" onClick={onClose} className="font-light absolute right-4 top-4 rounded-lg p-2 text-white hover:bg-white/5 hover:text-white" aria-label="Fermer"><X className="h-4 w-4" /></button>
        <div className="mb-5 flex items-center gap-3">
          <div className="rounded-xl border border-[#38BDF8]/25 bg-[#38BDF8]/10 p-2.5 text-[#7DD3FC]"><Smartphone className="h-5 w-5" /></div>
          <div><h2 id="phone-camera-title" className="font-display text-lg text-white">Connecter un téléphone</h2><p className="font-light text-xs text-white">Flux WebRTC chiffré de pair à pair</p></div>
        </div>

        <div className="mx-auto flex h-[220px] w-[220px] items-center justify-center rounded-2xl bg-white p-3 shadow-[0_0_45px_rgba(56,189,248,.12)]">
          {session ? <QRCodeSVG value={phoneUrl} size={196} level="M" /> : <LoaderCircle className="h-8 w-8 animate-spin text-[#0F172A]" />}
        </div>

        <div className="font-normal mt-5 flex items-center justify-center gap-2 text-sm text-white">
          <LoaderCircle className="h-4 w-4 animate-spin text-[#38BDF8]" /><span>{stateLabel}</span>
        </div>
        <ol className="font-light mt-4 space-y-1.5 text-xs text-white"><li>1. Scannez ce QR code avec le téléphone.</li><li>2. Autorisez la caméra arrière dans le navigateur.</li><li>3. Appuyez sur « Démarrer la diffusion ».</li></ol>

        {phoneUrl && <div className="mt-4 rounded-lg border border-white/8 bg-black/25 px-3 py-2"><p className="font-light mb-1 font-mono text-[9px] uppercase tracking-wider text-white">URL temporaire</p><p className="font-normal truncate font-mono text-[10px] text-white" title={phoneUrl}>{phoneUrl}</p></div>}

        {localOnly && <p className="mt-4 rounded-lg border border-[#F59E0B]/25 bg-[#F59E0B]/10 p-2.5 text-xs text-[#FCD34D]">Cette URL utilise localhost. Configurez NEXT_PUBLIC_CAMERA_PUBLIC_URL avec une URL HTTPS accessible au téléphone.</p>}
        {error && <p className="mt-3 rounded-lg border border-[#EF4444]/25 bg-[#EF4444]/10 p-2.5 text-xs text-[#FCA5A5]">{error}</p>}

        <div className="mt-5 flex gap-2">
          <button type="button" disabled={!session} onClick={async () => { await navigator.clipboard.writeText(phoneUrl); setCopied(true); }} className="flex flex-1 items-center justify-center gap-2 rounded-xl border border-[#38BDF8]/25 bg-[#38BDF8]/10 px-3 py-2.5 text-xs font-semibold text-[#7DD3FC] disabled:opacity-40">
            {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}{copied ? "Lien copié" : "Copier le lien"}
          </button>
          <button type="button" onClick={onCancel} className="font-normal rounded-xl border border-white/10 px-4 py-2.5 text-xs text-white hover:bg-white/5">Annuler</button>
        </div>
      </div>
    </div>
  );
}
