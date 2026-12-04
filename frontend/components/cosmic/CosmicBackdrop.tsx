"use client";

import React from "react";

/**
 * Layered Deep Space Observatory atmospheric backdrop:
 * - #050711 deep-space canvas
 * - Slow-drifting nebula radial gradients (#101A3A -> #312E81 -> #172554)
 * - Soft cosmic cyan (#38BDF8) and galactic violet (#A78BFA) ambient diffusion
 * - Subtle starfield, orbital arc silhouette, and fine optical grain
 */
export function CosmicBackdrop() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden bg-[#050711]"
    >
      {/* Atmospheric Base Gradient */}
      <div
        className="absolute inset-0 opacity-90"
        style={{
          background:
            "radial-gradient(ellipse 80% 55% at 50% -10%, rgba(16, 26, 58, 0.85) 0%, rgba(8, 13, 27, 0.6) 55%, #050711 100%)",
        }}
      />

      {/* Slow-moving Nebula Radial Diffusion (Upper Left Cyan-Indigo) */}
      <div
        className="animate-nebula-slow absolute -left-32 -top-24 h-[540px] w-[620px] rounded-full opacity-30 blur-[110px]"
        style={{
          background:
            "radial-gradient(circle, rgba(56, 189, 248, 0.22) 0%, rgba(49, 46, 129, 0.28) 45%, transparent 72%)",
        }}
      />

      {/* Deep Violet Galactic Cloud (Mid Right) */}
      <div
        className="animate-nebula-slow absolute -right-40 top-1/4 h-[620px] w-[640px] rounded-full opacity-25 blur-[130px]"
        style={{
          animationDelay: "-18s",
          background:
            "radial-gradient(circle, rgba(167, 139, 250, 0.22) 0%, rgba(36, 27, 70, 0.35) 50%, transparent 75%)",
        }}
      />

      {/* Subtle Lower Horizon Nebula Glow */}
      <div
        className="absolute -bottom-48 left-1/3 h-[420px] w-[680px] rounded-full opacity-20 blur-[120px]"
        style={{
          background:
            "radial-gradient(circle, rgba(96, 165, 250, 0.18) 0%, rgba(23, 37, 84, 0.35) 55%, transparent 75%)",
        }}
      />

      {/* Subtle Crisp Starfield & Orbital Arc Silhouette */}
      <svg
        className="absolute inset-0 h-full w-full opacity-45"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <radialGradient id="celestial-limb" cx="50%" cy="50%" r="50%">
            <stop offset="65%" stopColor="rgba(56, 189, 248, 0)" />
            <stop offset="97%" stopColor="rgba(129, 140, 248, 0.08)" />
            <stop offset="100%" stopColor="rgba(56, 189, 248, 0)" />
          </radialGradient>
        </defs>

        {/* Distant Celestial Horizon Arc */}
        <circle
          cx="82%"
          cy="14%"
          r="340"
          fill="url(#celestial-limb)"
          stroke="rgba(125, 211, 252, 0.07)"
          strokeWidth="1"
        />
        <circle
          cx="82%"
          cy="14%"
          r="460"
          fill="none"
          stroke="rgba(148, 163, 184, 0.04)"
          strokeDasharray="3 8"
          strokeWidth="1"
        />

        {/* Restrained Deterministic Star Field */}
        <g fill="#E2E8F0">
          <circle cx="8%" cy="14%" r="0.9" opacity="0.55" />
          <circle cx="15%" cy="28%" r="0.7" opacity="0.35" />
          <circle cx="23%" cy="9%" r="1.1" opacity="0.6" />
          <circle cx="31%" cy="41%" r="0.6" opacity="0.3" />
          <circle cx="38%" cy="19%" r="0.8" opacity="0.45" />
          <circle cx="47%" cy="7%" r="1.0" opacity="0.5" />
          <circle cx="54%" cy="32%" r="0.7" opacity="0.32" />
          <circle cx="63%" cy="16%" r="0.9" opacity="0.5" />
          <circle cx="71%" cy="27%" r="0.6" opacity="0.35" />
          <circle cx="79%" cy="8%" r="1.1" opacity="0.65" />
          <circle cx="89%" cy="22%" r="0.8" opacity="0.45" />
          <circle cx="94%" cy="39%" r="0.7" opacity="0.35" />
          <circle cx="12%" cy="68%" r="0.8" opacity="0.4" />
          <circle cx="27%" cy="79%" r="1.0" opacity="0.45" />
          <circle cx="44%" cy="84%" r="0.7" opacity="0.3" />
          <circle cx="67%" cy="73%" r="0.9" opacity="0.45" />
          <circle cx="86%" cy="64%" r="0.8" opacity="0.4" />
          <circle cx="92%" cy="88%" r="1.0" opacity="0.5" />
        </g>

        {/* Subtle Cyan & Lavender Accent Stars */}
        <circle cx="19%" cy="18%" r="1.2" fill="#38BDF8" opacity="0.45" />
        <circle cx="74%" cy="12%" r="1.3" fill="#A78BFA" opacity="0.45" />
        <circle cx="59%" cy="62%" r="1.1" fill="#60A5FA" opacity="0.35" />
      </svg>

      {/* Extremely Subtle Optical Grain */}
      <div
        className="absolute inset-0 opacity-[0.025]"
        style={{
          backgroundImage:
            "radial-gradient(rgba(226,232,240,0.45) 0.5px, transparent 0.5px)",
          backgroundSize: "18px 18px",
        }}
      />
    </div>
  );
}
