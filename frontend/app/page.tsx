"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BatteryCharging,
  CheckCircle2,
  Crosshair,
  Database,
  Flame,
  LayoutGrid,
  Radio,
  Satellite,
  ShieldAlert,
  Wind,
} from "lucide-react";
import { UI_COPY, type UILang } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import WebThreads from "@/components/cosmic/WebThreads";
import { DroneApi } from "@/services/droneApi";

export default function LandingPage() {
  const [lang, setLang] = useState<UILang>("fr");
  const copy = UI_COPY[lang];

  const [p2p3Live, setP2p3Live] = useState<boolean | null>(null);
  const [droneLive, setDroneLive] = useState<boolean | null>(null);
  const [depotCount, setDepotCount] = useState<number>(2);

  useEffect(() => {
    let cancelled = false;
    fetch("/backend/health")
      .then((r) => {
        if (!cancelled) setP2p3Live(r.ok);
      })
      .catch(() => {
        if (!cancelled) setP2p3Live(false);
      });

    DroneApi.health()
      .then(() => {
        if (!cancelled) setDroneLive(true);
        return DroneApi.listDepots();
      })
      .then((d) => {
        if (!cancelled && d.length > 0) setDepotCount(d.length);
      })
      .catch(() => {
        if (!cancelled) setDroneLive(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div
      lang={lang}
      dir={lang === "ar" ? "rtl" : "ltr"}
      className="relative min-h-screen overflow-x-clip text-[#E2E8F0]"
    >
      {/* Full-Viewport React Bits <WebThreads /> Astronomical Glass Backdrop */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 z-0 bg-[#04060E]"
      >
        <WebThreads
          colors={["#E5B84B", "#F6D583", "#38BDF8", "#818CF8", "#B8861D"]}
          coreColor="#FFFBEB"
          backgroundColor="transparent"
          threadCount={7}
          spread={0.22}
          speed={0.18}
          frequency={4.6}
          glow={0.028}
          brightness={0.72}
          opacity={0.9}
          depth={0.35}
          pulses={0.25}
          shimmer
          mouseInteraction
          mouseStrength={0.6}
          pulseOnClick
          intro
        />
        {/* Celestial vignette for crisp typography contrast over live threads */}
        <div
          className="absolute inset-0"
          style={{
            background:
              "radial-gradient(ellipse 80% 55% at 50% 0%, rgba(229, 184, 75, 0.08), transparent 65%), radial-gradient(circle at 20% 80%, rgba(56, 189, 248, 0.07), transparent 55%), linear-gradient(180deg, rgba(4, 6, 14, 0.25) 0%, rgba(4, 6, 14, 0.55) 100%)",
          }}
        />
      </div>

      {/* FOREGROUND TRANSPARENT GLASS CONTENT */}
      <div className="relative z-10 min-h-screen">
        {/* Top Observatory Navigation */}
        <header className="astro-nav sticky top-0 z-30 border-b">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-3.5">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#E5B84B]/40 bg-[#0D1426]/65 text-[#F6D583] shadow-[inset_0_1px_0_rgba(246,213,131,0.22),0_0_14px_rgba(229,184,75,0.18)]">
                <Satellite className="h-4.5 w-4.5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-display text-[18px] font-semibold tracking-[0.06em] text-[#F8FAFC]">
                    OEW
                  </span>
                  <span className="text-[12px] text-[#E5B84B]/45">|</span>
                  <span className="text-[13px] font-medium text-[#CBD5E1]">
                    {copy.brandTitle}
                  </span>
                </div>
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#F6D583]/70">
                  ECLIPSA OBSERVATORY • TELL ATLAS SECTOR
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <div className="astro-well flex items-center rounded-lg p-0.5 font-mono text-[11px]">
                {(["fr", "ar", "en"] as const).map((code) => (
                  <button
                    key={code}
                    type="button"
                    onClick={() => setLang(code)}
                    className={cn(
                      "rounded-md px-2 py-1 uppercase transition-colors",
                      lang === code
                        ? "border border-[#E5B84B]/35 bg-[#E5B84B]/20 font-medium text-[#F6D583]"
                        : "text-[#94A3B8] hover:text-[#E2E8F0]"
                    )}
                  >
                    {code}
                  </button>
                ))}
              </div>

              <Link
                href="/cockpit"
                className="astro-btn-gold inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-[12px] font-semibold"
              >
                <span>{copy.landing.enterCockpit}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        </header>

        {/* Hero Section */}
        <main className="mx-auto max-w-7xl px-5 py-12 lg:py-16">
          <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
            {/* Left Narrative & CTAs */}
            <div
              className="cosmic-enter space-y-6 lg:col-span-7"
              style={{ "--stagger": 0 } as React.CSSProperties}
            >
              <div className="astro-well inline-flex items-center gap-2 rounded-lg px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-[#F6D583]">
                <Radio className="h-3.5 w-3.5 text-[#E5B84B]" />
                <span>{copy.landing.badge}</span>
              </div>

              <h1 className="font-display text-[34px] font-medium leading-[1.1] tracking-[-0.03em] text-[#F8FAFC] sm:text-[46px]">
                {copy.landing.headline}
              </h1>

              <p className="max-w-2xl text-[15px] leading-relaxed text-[#CBD5E1]/90">
                {copy.landing.subhead}
              </p>

              {/* Primary & Secondary Action Buttons */}
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  href="/cockpit"
                  className="astro-btn-gold inline-flex items-center gap-2 rounded-xl px-5 py-3 text-[13px] font-semibold"
                >
                  <Crosshair className="h-4 w-4" />
                  <span>{copy.landing.enterCockpit}</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>

                <Link
                  href="/workspace"
                  className="astro-glass astro-hover inline-flex items-center gap-2 rounded-xl px-5 py-3 text-[13px] font-medium text-[#E2E8F0]"
                >
                  <LayoutGrid className="h-4 w-4 text-[#E5B84B]" />
                  <span>{copy.landing.openAnalytics}</span>
                </Link>
              </div>

              {/* Live Connected Services Strip */}
              <div className="grid grid-cols-1 gap-3 pt-2 sm:grid-cols-3">
                <div className="astro-glass rounded-xl px-3.5 py-3">
                  <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.08em] text-[#94A3B8]">
                    <span>P2/P3 Wildfire API</span>
                    <span
                      className={cn(
                        "h-2 w-2 rounded-full",
                        p2p3Live
                          ? "bg-[#22C55E] shadow-[0_0_8px_rgba(34,197,94,0.7)]"
                          : "bg-[#E5B84B]"
                      )}
                    />
                  </div>
                  <p className="mt-1.5 font-mono text-[12px] font-medium text-[#E2E8F0] tabular-nums">
                    {p2p3Live ? "ONLINE (:8000)" : "DEMO READY"}
                  </p>
                </div>

                <div className="astro-glass rounded-xl px-3.5 py-3">
                  <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.08em] text-[#94A3B8]">
                    <span>UAV Ops M8–M11</span>
                    <span
                      className={cn(
                        "h-2 w-2 rounded-full",
                        droneLive
                          ? "bg-[#22C55E] shadow-[0_0_8px_rgba(34,197,94,0.7)]"
                          : "bg-[#E5B84B]"
                      )}
                    />
                  </div>
                  <p className="mt-1.5 font-mono text-[12px] font-medium text-[#E2E8F0] tabular-nums">
                    {droneLive ? `ONLINE (${depotCount} DEPOTS)` : "STANDBY"}
                  </p>
                </div>

                <div className="astro-glass rounded-xl px-3.5 py-3">
                  <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.08em] text-[#94A3B8]">
                    <span>M0 Snapshot B</span>
                    <CheckCircle2 className="h-3.5 w-3.5 text-[#E5B84B]" />
                  </div>
                  <p className="mt-1.5 font-mono text-[12px] font-medium text-[#F6D583] tabular-nums">
                    81/81 VERIFIED
                  </p>
                </div>
              </div>
            </div>

            {/* Right Live Mission Preview Glass Panel */}
            <div
              className="cosmic-enter lg:col-span-5"
              style={{ "--stagger": 2 } as React.CSSProperties}
            >
              <div className="astro-glass-elevated rounded-2xl p-5">
                <div className="flex items-center justify-between border-b border-[#E5B84B]/18 pb-3.5">
                  <div className="flex items-center gap-2.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-[#EF4444] shadow-[0_0_10px_rgba(239,68,68,0.65)]" />
                    <span className="font-display text-[15px] font-medium text-[#F8FAFC]">
                      Incident KAB-0412 — Kabylie
                    </span>
                  </div>
                  <span className="rounded-md border border-[#E5B84B]/35 bg-[#E5B84B]/15 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-[#F6D583]">
                    SIMULATION
                  </span>
                </div>

                <div className="mt-4 space-y-2.5 text-[12px]">
                  <div className="astro-well flex items-center justify-between rounded-xl p-3">
                    <span className="flex items-center gap-2 text-[#CBD5E1]">
                      <Flame className="h-4 w-4 text-[#F6D583]" />
                      Détections FIRMS + EONET
                    </span>
                    <span className="font-mono font-medium text-[#F6D583] tabular-nums">
                      96 MW Peak
                    </span>
                  </div>

                  <div className="astro-well flex items-center justify-between rounded-xl p-3">
                    <span className="flex items-center gap-2 text-[#CBD5E1]">
                      <Wind className="h-4 w-4 text-[#38BDF8]" />
                      Propagation +1h / +3h / +6h
                    </span>
                    <span className="font-mono text-[#38BDF8] tabular-nums">
                      28 km/h NO
                    </span>
                  </div>

                  <div className="astro-well flex items-center justify-between rounded-xl p-3">
                    <span className="flex items-center gap-2 text-[#CBD5E1]">
                      <ShieldAlert className="h-4 w-4 text-[#EF4444]" />
                      GF-02 Hôpital Azazga
                    </span>
                    <span className="rounded-md border border-[#EF4444]/35 bg-[#EF4444]/15 px-2 py-0.5 font-mono text-[10px] font-medium text-[#FCA5A5] tabular-nums">
                      ETI 1h 50m
                    </span>
                  </div>

                  <div className="astro-well rounded-xl border-[#E5B84B]/30 p-3.5">
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-1.5 font-medium text-[#F6D583]">
                        <BatteryCharging className="h-4 w-4 text-[#E5B84B]" />
                        Atlas-Recon-X1 • DEPOT-TIZI
                      </span>
                      <span className="rounded-md border border-[#22C55E]/40 bg-[#22C55E]/20 px-2 py-0.5 font-mono text-[10px] font-medium text-[#4ADE80]">
                        GO (simulé)
                      </span>
                    </div>
                    <div className="mt-2.5 grid grid-cols-2 gap-2 font-mono text-[11px] text-[#CBD5E1] tabular-nums">
                      <div>Couverture: 96 %</div>
                      <div className="text-right text-[#4ADE80]">
                        Batterie retour: 24 %
                      </div>
                    </div>
                  </div>
                </div>

                <div className="mt-4 pt-1">
                  <Link
                    href="/cockpit"
                    className="astro-well astro-hover flex w-full items-center justify-center gap-2 rounded-xl py-2.5 font-mono text-[11px] font-medium uppercase tracking-wider text-[#F6D583]"
                  >
                    <span>Entrer dans le Cockpit Interactif</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            </div>
          </div>

          {/* 4-Stage Architecture Grid */}
          <section className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            {[
              {
                step: "M0",
                title: "Ingestion Déterministe",
                desc: "15 000 détections FIRMS, 5 773 grilles vent/pente, 4 géofences protégées et 2 dépôts UAV vérifiés par manifeste SHA-256.",
                icon: Database,
                accent: "text-[#F6D583]",
              },
              {
                step: "P2 / P3",
                title: "Propagation & Alertes",
                desc: "Front de feu anisotrope (+1h/+3h/+6h), intersections Shapely ETI, score pondéré et journal d'audit des alertes.",
                icon: Flame,
                accent: "text-[#E5B84B]",
              },
              {
                step: "M8 – M11",
                title: "Faisabilité & Batterie UAV",
                desc: "Vérification vent/rafales, planification lawnmower multi-sorties, réserve retour 20 %, fenêtres de lancement et RTB.",
                icon: BatteryCharging,
                accent: "text-[#38BDF8]",
              },
              {
                step: "UI / WS",
                title: "Cockpit Temps Réel",
                desc: "Lecture WebSocket télémétrie drone, injection d'événements scénario Avant/Après, export PDF et bascule FR / AR / EN.",
                icon: Satellite,
                accent: "text-[#F6D583]",
              },
            ].map((card, idx) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.step}
                  className="astro-glass astro-hover cosmic-enter rounded-xl p-4.5"
                  style={{ "--stagger": idx + 3 } as React.CSSProperties}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] font-medium uppercase tracking-[0.12em] text-[#F6D583]/70">
                      MODULE {card.step}
                    </span>
                    <Icon className={cn("h-4 w-4", card.accent)} />
                  </div>
                  <h2 className="mt-2.5 font-display text-[15px] font-medium text-[#F8FAFC]">
                    {card.title}
                  </h2>
                  <p className="mt-1.5 text-[12px] leading-relaxed text-[#CBD5E1]/80">
                    {card.desc}
                  </p>
                </div>
              );
            })}
          </section>

          {/* Footer Disclaimer */}
          <footer className="mt-12 border-t border-[#E5B84B]/18 pt-5 text-center font-mono text-[11px] text-[#94A3B8]">
            {copy.landing.disclaimer}
          </footer>
        </main>
      </div>
    </div>
  );
}
