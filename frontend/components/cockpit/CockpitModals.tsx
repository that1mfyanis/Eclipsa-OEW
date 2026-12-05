"use client";

import React, { useEffect, useState } from "react";
import {
  BatteryCharging,
  Clock,
  Flame,
  History,
  Wind,
  X,
} from "lucide-react";
import { cn, formatDateTimeUtc, formatFlightDuration } from "@/lib/utils";
import {
  P4_DECISION_LABELS,
  P4_STATUS_LABELS,
  p4InputSourceLabel,
  p4ReasonLabel,
  p4WindLine,
  m11EventLabel,
  DroneApi,
  type DroneScenarioRevision,
  type DronePreliminaryComparison,
  type DroneSortiePlan,
  type DroneCoveragePlanResult,
  type DroneDepot,
  type DroneScenarioDiff,
  type DroneWeatherSample,
  type LaunchWindowsResponse,
} from "@/services/droneApi";

export type ActiveCockpitModal =
  | null
  | "hotspot"
  | "wind"
  | "depot"
  | "diff";

interface CockpitModalsProps {
  modal: ActiveCockpitModal;
  onClose: () => void;
  onInjectHotspot: (frpMw: number, latOffset: number, lonOffset: number) => void;
  windSpeedKmh: number;
  windFromDeg: number;
  onApplyWind: (speedKmh: number, fromDeg: number) => Promise<void>;
  depots: DroneDepot[];
  selectedDepotId: string;
  depotAvailable: boolean | null;
  batteryPct: number | null;
  maxGustKmh: number | null;
  coveragePlan: DroneCoveragePlanResult | null;
  planWind: DroneWeatherSample | null;
  planNote?: string | null;
  launchWindows: LaunchWindowsResponse | null;
  /** Audit 4C: rank every depot with the preliminary M8 check (null when there is no target). */
  onComparePreliminary: (() => Promise<DronePreliminaryComparison>) | null;
  onPlanSorties: (() => Promise<DroneSortiePlan>) | null;
  reachabilityShown: boolean;
  onToggleReachability: () => Promise<void>;
  onUpdateDepotPlan: (params: {
    depotId: string;
    available: boolean | null;
    batteryPct: number | null;
    maxGustKmh: number | null;
  }) => Promise<void>;
  onCheckLaunchWindows: () => Promise<void>;
  scenarioDiff: DroneScenarioDiff | null;
  /** Audit 4E: send one SYNTHETIC M11 event for the selected footprint and re-plan under it. */
  onScenarioEvent: (event: { event_type: string; payload: Record<string, unknown> }) => Promise<void>;
}

export function CockpitModals({
  modal,
  onClose,
  onInjectHotspot,
  windSpeedKmh,
  windFromDeg,
  onApplyWind,
  depots,
  selectedDepotId,
  depotAvailable,
  batteryPct,
  maxGustKmh,
  coveragePlan,
  planWind,
  planNote,
  launchWindows,
  onUpdateDepotPlan,
  onComparePreliminary,
  onPlanSorties,
  reachabilityShown,
  onToggleReachability,
  onCheckLaunchWindows,
  scenarioDiff,
  onScenarioEvent,
}: CockpitModalsProps) {
  const [frp, setFrp] = useState(118);
  const [scenGust, setScenGust] = useState(40);
  const [scenWindLimit, setScenWindLimit] = useState(42);
  const [scenReserve, setScenReserve] = useState(20);
  const [revisions, setRevisions] = useState<DroneScenarioRevision[] | null>(null);
  const [replay, setReplay] = useState<{ rev: string; text: string } | null>(null);
  const [saved, setSaved] = useState<{ scenario_id: string; file: string }[] | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [prelim, setPrelim] = useState<DronePreliminaryComparison | string | null>(null);
  const [sorties, setSorties] = useState<DroneSortiePlan | string | null>(null);
  const diffScenarioId = scenarioDiff?.scenario_id ?? null;
  const diffRevision = scenarioDiff?.after_revision_id ?? null;
  useEffect(() => {
    if (modal !== "diff") return;
    let cancelled = false;
    DroneApi.listSavedScenarios()
      .then((list) => { if (!cancelled) setSaved(list); })
      .catch(() => { if (!cancelled) setSaved(null); });
    if (diffScenarioId) DroneApi.listScenarioRevisions(diffScenarioId)
      .then((list) => { if (!cancelled) setRevisions(list); })
      .catch(() => { if (!cancelled) setRevisions(null); });
    return () => { cancelled = true; };
  }, [modal, diffScenarioId, diffRevision]);
  const [latOff, setLatOff] = useState(0.008);
  const [lonOff, setLonOff] = useState(0.012);

  const [windSpd, setWindSpd] = useState(windSpeedKmh);
  const [windDir, setWindDir] = useState(windFromDeg);

  const [depotId, setDepotId] = useState(selectedDepotId);
  const [avail, setAvail] = useState<boolean | null>(depotAvailable);
  const [batt, setBatt] = useState<number | null>(batteryPct);
  const [gustLimit, setGustLimit] = useState<string>(
    maxGustKmh !== null ? String(maxGustKmh) : ""
  );
  const [busy, setBusy] = useState(false);
  const selectedDepot = depots.find((d) => d.depot_id === depotId) ?? null;

  if (!modal) return null;

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-[#04060E]/72 p-4 backdrop-blur-md">
      <div className="astro-glass-elevated w-full max-w-xl rounded-2xl">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-[#E5B84B]/20 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            {modal === "hotspot" && <Flame className="h-4 w-4 text-[#F6D583]" />}
            {modal === "wind" && <Wind className="h-4 w-4 text-[#E5B84B]" />}
            {modal === "depot" && (
              <BatteryCharging className="h-4 w-4 text-[#F6D583]" />
            )}
            {modal === "diff" && <History className="h-4 w-4 text-[#E5B84B]" />}
            <h3 className="font-display text-[15px] font-medium text-white">
              {modal === "hotspot" && "Injecter un point chaud synthétique"}
              {modal === "wind" && "Modifier les conditions de vent (Scénario M11)"}
              {modal === "depot" && "État du dépôt, batterie UAV & fenêtres de lancement"}
              {modal === "diff" && "Scénario M11 : événements synthétiques, révisions, comparaison"}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="font-light rounded-lg p-1 text-white transition-colors hover:bg-[#1E2D4B]/50 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="max-h-[75vh] overflow-y-auto p-5 text-[12px]">
          {modal === "hotspot" && (
            <div className="space-y-3.5">
              <p className="font-light text-white">
                Ajoute un point chaud SYNTHÉTIQUE (événement NEW_HOTSPOT) à une nouvelle
                révision M11 du scénario de cette emprise, décalé du premier sommet de
                l&apos;emprise. Il est enregistré et affiché, mais ne modifie ni l&apos;emprise
                ni le plan : le regroupement M1–M3 n&apos;existe pas.
              </p>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    FRP (MW)
                  </label>
                  <input
                    type="number"
                    value={frp}
                    onChange={(e) => setFrp(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Δ Lat (°)
                  </label>
                  <input
                    type="number"
                    step="0.002"
                    value={latOff}
                    onChange={(e) => setLatOff(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Δ Lon (°)
                  </label>
                  <input
                    type="number"
                    step="0.002"
                    value={lonOff}
                    onChange={(e) => setLonOff(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="font-normal astro-well astro-hover rounded-lg px-3.5 py-1.5 text-white hover:text-white"
                >
                  Annuler
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onInjectHotspot(frp, latOff, lonOff);
                    onClose();
                  }}
                  className="astro-btn-gold rounded-lg px-4 py-1.5 font-semibold"
                >
                  Injecter le point chaud
                </button>
              </div>
            </div>
          )}

          {modal === "wind" && (
            <div className="space-y-3.5">
              <p className="font-light text-white">
                Crée une révision de scénario M11 avec un vent synthétique
                (WIND_VECTOR_CHANGE) et recalcule la décision P4 sous cette révision.
                Le modèle de propagation du navigateur suit aussi ce vent.
              </p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Vitesse du vent (km/h)
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="95"
                    value={windSpd}
                    onChange={(e) => setWindSpd(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                  <span className="font-light mt-1 block font-mono text-[10px] text-white">
                    Limite de vent : {selectedDepot ? `${Math.round(selectedDepot.profile.max_sustained_wind_ms * 3.6)} km/h (${selectedDepot.profile.model})` : "profil du dépôt indisponible"}
                  </span>
                </div>
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Direction FROM (°)
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="359"
                    value={windDir}
                    onChange={(e) => setWindDir(Number(e.target.value))}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                  <span className="font-light mt-1 block font-mono text-[10px] text-white">
                    315° = NO • 270° = O • 90° = E
                  </span>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="font-normal astro-well astro-hover rounded-lg px-3.5 py-1.5 text-white"
                >
                  Annuler
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await onApplyWind(windSpd, windDir);
                      onClose();
                    } finally {
                      setBusy(false);
                    }
                  }}
                  className="astro-btn-gold rounded-lg px-4 py-1.5 font-semibold"
                >
                  {busy ? "Recalcul M8/M9..." : "Appliquer & Replanifier"}
                </button>
              </div>
            </div>
          )}

          {modal === "depot" && (
            <div className="max-h-[70vh] space-y-4 overflow-y-auto pr-1">
              {/* Audit 4C: launch inputs. Unknown is a real choice: the depot file leaves both empty. */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Dépôt UAV ({selectedDepot?.profile.model ?? "profil inconnu"})
                  </label>
                  <select
                    value={depotId}
                    onChange={(e) => setDepotId(e.target.value)}
                    className="font-medium astro-well mt-1 w-full rounded-lg bg-[#080D1B] px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  >
                    {depots.map((d) => (
                      <option key={d.depot_id} value={d.depot_id}>
                        {d.depot_id} — {d.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Disponibilité du dépôt
                  </label>
                  <select
                    value={avail === null ? "unknown" : avail ? "yes" : "no"}
                    onChange={(e) =>
                      setAvail(e.target.value === "unknown" ? null : e.target.value === "yes")
                    }
                    className="font-medium astro-well mt-1 w-full rounded-lg bg-[#080D1B] px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  >
                    <option value="unknown">Inconnue (fichier dépôt)</option>
                    <option value="yes">Disponible (valeur simulée)</option>
                    <option value="no">Indisponible (valeur simulée)</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="flex items-center justify-between text-[11px]">
                    <span className="font-light font-mono uppercase tracking-wider text-white">
                      Batterie initiale
                    </span>
                    <span className="flex items-center gap-1.5 font-mono text-[10px] text-white">
                      <input
                        type="checkbox"
                        checked={batt !== null}
                        onChange={(e) => setBatt(e.target.checked ? 100 : null)}
                        className="h-3.5 w-3.5 accent-[#E5B84B]"
                      />
                      valeur simulée
                    </span>
                  </label>
                  {batt !== null ? (
                    <>
                      <input
                        type="range"
                        min="10"
                        max="100"
                        value={batt}
                        onChange={(e) => setBatt(Number(e.target.value))}
                        className="mt-2 w-full accent-[#E5B84B]"
                      />
                      <span className="font-mono text-[11px] font-medium text-[#F6D583]">{batt} %</span>
                    </>
                  ) : (
                    <div className="mt-2 font-mono text-[11px] text-white">Inconnue (fichier dépôt)</div>
                  )}
                </div>

                <div>
                  <label className="font-light block font-mono text-[10px] uppercase tracking-wider text-white">
                    Limite de rafale (km/h, valeur simulée)
                  </label>
                  <input
                    type="number"
                    placeholder="Non configurée"
                    value={gustLimit}
                    onChange={(e) => setGustLimit(e.target.value)}
                    className="font-medium astro-well mt-1 w-full rounded-lg px-2.5 py-1.5 font-mono text-white focus:border-[#E5B84B] focus:outline-none"
                  />
                </div>
              </div>

              {selectedDepot && (
                <div className="astro-well rounded-xl p-3 font-mono text-[11px] text-white">
                  <div className="mb-1 font-light uppercase tracking-wider text-[10px]">
                    Profil drone ({selectedDepot.profile.model}, synthétique, base M0)
                  </div>
                  <div className="grid grid-cols-2 gap-x-3 gap-y-0.5 tabular-nums">
                    <span>Autonomie : {Math.round(selectedDepot.profile.max_battery_s / 60)} min</span>
                    <span>Croisière : {Math.round(selectedDepot.profile.cruise_airspeed_ms * 3.6)} km/h</span>
                    <span>Fauchée capteur : {Math.round(selectedDepot.profile.sensor_swath_m)} m</span>
                    <span>Vent max : {Math.round(selectedDepot.profile.max_sustained_wind_ms * 3.6)} km/h</span>
                    <span>
                      Rafale max :{" "}
                      {selectedDepot.profile.max_gust_ms !== null
                        ? `${Math.round(selectedDepot.profile.max_gust_ms * 3.6)} km/h`
                        : "non configurée"}
                    </span>
                    <span>Réserve retour : {Math.round(selectedDepot.profile.return_reserve_fraction * 100)} %</span>
                  </div>
                </div>
              )}

              {coveragePlan && <FeasibilityDetails plan={coveragePlan} planWind={planWind} planNote={planNote} />}

              {launchWindows && (
                <div className="astro-well rounded-xl p-3">
                  <div className="mb-1 flex items-center justify-between text-[11px]">
                    <span className="flex items-center gap-1.5 font-medium text-white">
                      <Clock className="h-3.5 w-3.5 text-[#E5B84B]" />
                      Fenêtres de lancement ({launchWindows.horizon_h} h, pas {launchWindows.step_min} min)
                    </span>
                    <span className="font-mono text-[10px] text-[#F6D583]">
                      {p4ReasonLabel(launchWindows.outcome)}
                    </span>
                  </div>
                  <div className="mb-2 font-mono text-[10px] font-light text-white">
                    Depuis {formatDateTimeUtc(launchWindows.start)} •{" "}
                    {launchWindows.incident_id === "REQUEST-GEOMETRY"
                      ? "périmètre affiché"
                      : launchWindows.incident_id}
                    {launchWindows.first_go_launch_at
                      ? ` • premier GO ${formatDateTimeUtc(launchWindows.first_go_launch_at)}`
                      : ""}
                  </div>
                  <div className="grid grid-cols-4 gap-1.5 sm:grid-cols-7 font-mono text-[10px]">
                    {launchWindows.windows.map((w) => (
                      <div
                        key={w.launch_at}
                        title={w.reason_codes.map(p4ReasonLabel).join(" • ")}
                        className={cn(
                          "rounded-lg border p-1.5 text-center",
                          w.decision === "SIMULATED_GO"
                            ? "border-[#22C55E]/35 bg-[#22C55E]/12 text-[#4ADE80]"
                            : w.decision === "SIMULATED_NO_GO"
                              ? "border-[#EF4444]/35 bg-[#EF4444]/12 text-[#FCA5A5]"
                              : "border-[#F59E0B]/35 bg-[#F59E0B]/12 text-[#FCD34D]"
                        )}
                      >
                        <div className="font-semibold">
                          {w.launch_at.slice(11, 16)}Z
                        </div>
                        <div className="text-[9px]">
                          {w.decision === "SIMULATED_GO"
                            ? "GO"
                            : w.decision === "SIMULATED_NO_GO"
                              ? "NO GO"
                              : "ND"}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="astro-well space-y-1.5 rounded-xl p-3 font-mono text-[11px] text-white">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-light">Comparaison des dépôts (pré-sélection M8)</span>
                  <button
                    type="button"
                    disabled={!onComparePreliminary || busy}
                    onClick={async () => {
                      if (!onComparePreliminary) return;
                      setBusy(true);
                      try {
                        setPrelim(await onComparePreliminary());
                      } catch (error) {
                        setPrelim(error instanceof Error ? error.message : "Comparaison indisponible");
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="astro-well astro-hover rounded px-2 py-0.5 disabled:opacity-50"
                  >
                    Comparer les dépôts
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await onToggleReachability();
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="astro-well astro-hover rounded px-2 py-0.5 disabled:opacity-50"
                  >
                    {reachabilityShown ? "Masquer la zone atteignable" : "Zone atteignable (carte)"}
                  </button>
                </div>
                <p className="text-white/70">
                  Borne basse en ligne droite (jamais un GO final), puis le même calcul avec un vent défavorable ;
                  valeurs simulées du dépôt sélectionné seulement.
                </p>
                {typeof prelim === "string" && <p>{prelim}</p>}
                {prelim && typeof prelim !== "string" && (
                  <ul className="space-y-1">
                    {prelim.ranking.ranked.map((r) => {
                      const adv = prelim.adverse?.[r.depot_id];
                      return (
                        <li key={r.depot_id}>
                          {r.rank}. {r.depot_id} • {P4_DECISION_LABELS[r.decision]} • {P4_STATUS_LABELS[r.status]}
                          {r.battery_margin_s !== null ? ` • marge ${fmtMin(r.battery_margin_s)}` : ""}
                          {r.reason_codes.length ? ` • ${r.reason_codes.map(p4ReasonLabel).join(", ")}` : ""}
                          {adv && (
                            <div className="pl-3 text-white/80">
                              Vent × {adv.adverse_parameters.wind_speed_multiplier} : {P4_DECISION_LABELS[adv.adverse.decision]}
                              {adv.status_changed ? " (statut changé)" : " (statut inchangé)"}
                              {adv.added_reason_codes.length ? ` • ajoute ${adv.added_reason_codes.map(p4ReasonLabel).join(", ")}` : ""}
                            </div>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>

              <div className="astro-well space-y-1.5 rounded-xl p-3 font-mono text-[11px] text-white">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-light">Plusieurs sorties (P7, simulation)</span>
                  <button
                    type="button"
                    disabled={!onPlanSorties || busy}
                    onClick={async () => {
                      if (!onPlanSorties) return;
                      setBusy(true);
                      try {
                        setSorties(await onPlanSorties());
                      } catch (error) {
                        setSorties(error instanceof Error ? error.message : "Plan multi-sorties indisponible");
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="astro-well astro-hover rounded px-2 py-0.5 disabled:opacity-50"
                  >
                    Planifier les sorties
                  </button>
                </div>
                {typeof sorties === "string" && <p>{sorties}</p>}
                {sorties && typeof sorties !== "string" && (
                  <>
                    <p>
                      {sorties.outcome}
                      {sorties.stop_reason ? ` (${sorties.stop_reason})` : ""} • {sorties.sorties_flown} sortie(s) simulée(s) • couverture{" "}
                      {(sorties.coverage_fraction * 100).toFixed(0)} % de {(sorties.target_area_m2 / 1e6).toFixed(2)} km²
                    </p>
                    <ul className="space-y-0.5">
                      {sorties.sorties.map((s) => (
                        <li key={s.sortie}>
                          {s.sortie}. {s.launch_at.slice(11, 16)} UTC • {s.status} • {s.flown ? "simulée" : "non simulée"}
                          {s.battery_pct_at_launch !== null ? ` • batterie ${s.battery_pct_at_launch} %` : " • batterie inconnue"}
                          {s.reason_codes.length ? ` • ${s.reason_codes.map(p4ReasonLabel).join(", ")}` : ""}
                        </li>
                      ))}
                    </ul>
                    <p className="text-white/70">
                      Rotation {sorties.assumptions.turnaround_min} min, batterie {sorties.assumptions.turnaround_battery_pct} % au
                      relancement : hypothèses {sorties.assumptions.classification}. {sorties.disclaimer}
                    </p>
                  </>
                )}
              </div>

              <div className="flex flex-wrap justify-between gap-2 pt-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await onCheckLaunchWindows();
                    } finally {
                      setBusy(false);
                    }
                  }}
                  className="rounded-lg border border-[#E5B84B]/40 bg-[#E5B84B]/12 px-3 py-1.5 font-medium text-[#F6D583] hover:bg-[#E5B84B]/22"
                >
                  Scanner fenêtres (+6h)
                </button>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={onClose}
                    className="font-normal astro-well astro-hover rounded-lg px-3.5 py-1.5 text-white"
                  >
                    Fermer
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await onUpdateDepotPlan({
                          depotId,
                          available: avail,
                          batteryPct: batt,
                          maxGustKmh: gustLimit ? Number(gustLimit) : null,
                        });
                        onClose();
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="astro-btn-gold rounded-lg px-4 py-1.5 font-semibold"
                  >
                    {busy ? "Planification..." : "Calculer Route & Batterie"}
                  </button>
                </div>
              </div>
            </div>
          )}

          {modal === "diff" && (
            <div className="space-y-3.5">
              <ScenarioEventControls
                depotId={selectedDepotId}
                busy={busy}
                gust={scenGust}
                setGust={setScenGust}
                windLimit={scenWindLimit}
                setWindLimit={setScenWindLimit}
                reserve={scenReserve}
                setReserve={setScenReserve}
                send={async (event) => {
                  setBusy(true);
                  try {
                    await onScenarioEvent(event);
                  } finally {
                    setBusy(false);
                  }
                }}
              />
              <div className="astro-well space-y-1 rounded-lg p-2 text-xs text-white">
                <p className="font-medium">Scénarios enregistrés (drone API)</p>
                {diffScenarioId && (
                  <button
                    type="button"
                    className="astro-well astro-hover rounded px-2 py-0.5"
                    onClick={async () => {
                      try {
                        const res = await DroneApi.saveScenario(diffScenarioId);
                        setSavedMsg(`Enregistré : ${res.file ?? res.scenario_id} • ${res.revisions} révisions, ${res.events} événements`);
                        setSaved(await DroneApi.listSavedScenarios());
                      } catch (error) {
                        setSavedMsg(error instanceof Error ? error.message : "Enregistrement impossible");
                      }
                    }}
                  >
                    Enregistrer ce scénario
                  </button>
                )}
                {saved === null ? (
                  <p className="text-white/70">Liste indisponible</p>
                ) : saved.length === 0 ? (
                  <p className="text-white/70">Aucun scénario enregistré</p>
                ) : (
                  <ul className="space-y-0.5 font-mono text-[11px]">
                    {saved.map((s) => (
                      <li key={s.scenario_id} className="flex items-center gap-2">
                        <span>{s.file}</span>
                        <button
                          type="button"
                          className="astro-well astro-hover rounded px-1.5"
                          onClick={async () => {
                            try {
                              const v = await DroneApi.loadSavedScenario(s.scenario_id);
                              setSavedMsg(`Chargé et vérifié : ${v.scenario.scenario_id} • révision ${v.current_revision.revision_id} • cibles ${v.targets.map((t) => `${t.incident_id}/${t.depot_id}`).join(", ") || "aucune"}`);
                            } catch (error) {
                              setSavedMsg(error instanceof Error ? error.message : "Chargement impossible");
                            }
                          }}
                        >
                          Charger
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {savedMsg && <p>{savedMsg}</p>}
              </div>
              {diffScenarioId && revisions && revisions.length > 0 && (
                <div className="astro-well space-y-1 rounded-lg p-2 text-xs text-white">
                  <p className="font-medium">Révisions du scénario ({revisions.length})</p>
                  <ul className="space-y-0.5 font-mono text-[11px]">
                    {revisions.map((r) => (
                      <li key={r.revision_id}>
                        {r.sequence} · {r.triggering_event_id ?? "base M0"} · {formatDateTimeUtc(r.generated_at)} · recalculés {r.recalculated_outputs.length} · repris {r.carried_over_outputs.length}
                      </li>
                    ))}
                  </ul>
                  <button
                    type="button"
                    className="astro-well astro-hover rounded px-2 py-0.5"
                    onClick={async () => {
                      try {
                        const res = await DroneApi.replayScenario(diffScenarioId);
                        setReplay({
                          rev: diffRevision ?? "",
                          text: res.equivalent
                            ? `Rejeu : ${res.revisions} révisions recalculées depuis la base M0, identiques`
                            : `Rejeu : écart à partir de ${res.first_mismatch_revision}`,
                        });
                      } catch (error) {
                        setReplay({ rev: diffRevision ?? "", text: error instanceof Error ? error.message : "Rejeu indisponible" });
                      }
                    }}
                  >
                    Rejouer et vérifier
                  </button>
                  {replay && replay.rev === diffRevision && <p>{replay.text}</p>}
                </div>
              )}
              {scenarioDiff ? (
                <div className="max-h-[65vh] space-y-3 overflow-auto text-xs text-white">
                  <p>Scénario simulé {scenarioDiff.scenario_id} • événements SYNTHÉTIQUES</p>
                  <p>Révision {scenarioDiff.before_revision_id} → {scenarioDiff.after_revision_id}</p>
                  <p className="text-white/70">{Object.entries(scenarioDiff.summary).map(([k, v]) => `${k.replaceAll("_", " ")} : ${v}`).join(" • ")}</p>
                  <ul>{scenarioDiff.events_between.map(event => (
                    <li key={event.event_id} title={event.event_type}>{m11EventLabel(event.event_type)} · {formatDateTimeUtc(event.effective_at)} · {event.event_id}</li>
                  ))}</ul>
                  {scenarioDiff.outputs.map(output => {
                    const fields = [...new Set(["status", "decision", ...output.changed_fields])].filter(field =>
                      revisionValue(output.before?.[field]) != null || revisionValue(output.after?.[field]) != null);
                    return <div key={output.key} className="astro-well rounded-lg p-2">
                      <p className="font-medium">{output.key}</p>
                      <p>{output.changed ? "Modifié" : output.recomputed ? "Recalculé · mêmes valeurs" : "Repris de la révision précédente"}</p>
                      <dl>{fields.map(field => <div key={field} className="grid grid-cols-3 gap-2">
                        <dt>{field.replaceAll("_", " ")}</dt>
                        <dd>{revisionValue(output.before?.[field]) ?? "—"}</dd>
                        <dd>{revisionValue(output.after?.[field]) ?? "—"}</dd>
                      </div>)}</dl>
                    </div>;
                  })}
                  <p className="text-white/70">{scenarioDiff.disclaimer}</p>
                </div>
              ) : <p className="text-xs text-white">Comparaison de révisions indisponible</p>}

              <div className="flex justify-end pt-1">
                <button
                  type="button"
                  onClick={onClose}
                  className="font-medium astro-well astro-hover rounded-lg px-4 py-1.5 text-white"
                >
                  Fermer
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

const fmtMin = (s: number | null | undefined) =>
  s === null || s === undefined ? "—" : formatFlightDuration(s);

/** Audit 4C: everything the P4 (M8) result says about the selected route, in words. */
function FeasibilityDetails({
  plan,
  planWind,
  planNote,
}: {
  plan: DroneCoveragePlanResult;
  planWind: DroneWeatherSample | null;
  planNote?: string | null;
}) {
  const f = plan.feasibility;
  const d = f.durations;
  const bat = f.battery;
  const wind = p4WindLine(f, planWind);
  const used = f.inputs_used;
  return (
    <div className="astro-well space-y-2 rounded-xl p-3 font-mono text-[11px] text-white">
      <div className="flex items-center justify-between gap-2">
        <span className="font-light">Faisabilité P4 (M8)</span>
        <span
          className={cn(
            "rounded-md px-2 py-0.5 font-medium",
            f.decision === "SIMULATED_GO"
              ? "bg-[#22C55E]/15 text-[#4ADE80]"
              : f.decision === "SIMULATED_NO_GO"
                ? "bg-[#EF4444]/15 text-[#FCA5A5]"
                : "bg-[#F59E0B]/15 text-[#FCD34D]"
          )}
        >
          {P4_DECISION_LABELS[f.decision]}
        </span>
      </div>
      <div>
        {P4_STATUS_LABELS[f.status]}
        {f.stage === "preliminary" ? " • pré-sélection seulement, pas de route finale" : ""}
        {f.generated_at ? ` • calculée pour ${formatDateTimeUtc(f.generated_at)} (${planNote ?? "heure des données M0"})` : ""}
      </div>
      {f.reason_codes.length > 0 && (
        <div>Motifs : {f.reason_codes.map(p4ReasonLabel).join(" • ")}</div>
      )}
      <div>
        Entrées : disponibilité{" "}
        {used.available
          ? `${used.available.value === null ? "inconnue" : used.available.value ? "oui" : "non"} (${p4InputSourceLabel(used.available.source)})`
          : "—"}
        {" • "}batterie{" "}
        {used.battery_pct
          ? `${used.battery_pct.value === null ? "inconnue" : `${used.battery_pct.value} %`} (${p4InputSourceLabel(used.battery_pct.source)})`
          : "—"}
        {used.max_gust_ms ? ` • limite de rafale ${Math.round(Number(used.max_gust_ms.value) * 3.6)} km/h (valeur simulée)` : ""}
      </div>
      {d && (
        <div className="tabular-nums">
          Durées : aller {fmtMin(d.outbound_s)} • relevé {fmtMin(d.survey_s)} • virages {fmtMin(d.turn_s)}
          {d.transit_s ? ` • transit ${fmtMin(d.transit_s)}` : ""} • retour {fmtMin(d.return_s)} •{" "}
          <strong className="font-semibold">total {fmtMin(d.total_s)}</strong>
        </div>
      )}
      {bat && (
        <div className="tabular-nums">
          Batterie : départ {bat.initial_battery_pct !== null ? `${bat.initial_battery_pct} %` : "inconnue"} • réserve
          retour {Math.round(bat.reserve_fraction * 100)} % • disponible {fmtMin(bat.available_s)} • requis{" "}
          {fmtMin(bat.required_s)} • marge {fmtMin(bat.margin_s)} • à l&apos;arrivée{" "}
          {bat.end_battery_pct !== null ? `${Math.round(bat.end_battery_pct)} %` : "—"} • réserve{" "}
          {bat.reserve_satisfied === null ? "non vérifiable" : bat.reserve_satisfied ? "respectée" : "non respectée"}
        </div>
      )}
      {f.battery && (
        <div className="text-[10px] font-light">
          Batterie estimée en temps de vol (pas de modèle d&apos;énergie) : pas de Wh ni de puissance.
        </div>
      )}
      {(wind || f.wind) && (
        <div className="tabular-nums">
          Vent utilisé : {wind ?? "—"}
          {f.wind?.max_sustained_wind_ms !== null && f.wind?.max_sustained_wind_ms !== undefined
            ? ` • limite ${Math.round(f.wind.max_sustained_wind_ms * 3.6)} km/h`
            : ""}
          {f.wind?.max_crosswind_ms !== null && f.wind?.max_crosswind_ms !== undefined
            ? ` • travers max ${Math.round(f.wind.max_crosswind_ms * 3.6)} km/h`
            : ""}
          {f.wind?.min_ground_speed_ms !== null && f.wind?.min_ground_speed_ms !== undefined
            ? ` • vitesse sol min ${Math.round(f.wind.min_ground_speed_ms * 3.6)} km/h`
            : ""}
        </div>
      )}
      {f.weather && (
        <div className="tabular-nums">
          Fraîcheur météo : âge max{" "}
          {f.weather.max_age_s !== null ? `${Math.round(f.weather.max_age_s / 60)} min` : "—"} • distance max{" "}
          {f.weather.max_distance_m !== null ? `${(f.weather.max_distance_m / 1000).toFixed(1)} km` : "—"}
          {f.weather.stale ? " • trop ancienne" : ""}
          {f.weather.too_far ? " • trop éloignée" : ""}
          {f.weather.missing ? " • manquante" : ""}
        </div>
      )}
      {f.gust && (
        <div>
          Rafales :{" "}
          {f.gust.evaluated
            ? `vérifiées (limite ${f.gust.max_gust_ms !== null ? `${Math.round(f.gust.max_gust_ms * 3.6)} km/h` : "—"})`
            : `non vérifiées${f.gust.observed_gust_available ? "" : " (aucune rafale observée dans la grille)"}${
                f.gust.max_gust_ms === null ? " (pas de limite configurée)" : ""
              }`}
          {" "}• signalé, ne bloque pas la décision
        </div>
      )}
      <div className="tabular-nums">
        Couverture modélisée : {plan.coverage_fraction == null ? "—" : Math.floor(plan.coverage_fraction * 100)} %
      </div>
      <div className="tabular-nums">
        Cible : {areaHa(plan.target_area_m2)} · couverte prévue : {areaHa(plan.covered_area_m2)} ·
        restante prévue : {areaHa(plan.uncovered_area_m2)} · lacunes : {plan.gap_count ?? "—"}
      </div>
      {plan.line_count != null && (
        <div className="tabular-nums">
          Axes de balayage : {plan.line_count} · orientation {plan.orientation_deg ?? "—"}°
          {" · "}espacement {plan.line_spacing_m ?? "—"} m · fauchée {plan.swath_m ?? "—"} m
        </div>
      )}
      {f.quality_flags.length > 0 && (
        <div className="text-[10px] font-light">
          Hypothèses : {f.quality_flags.map(p4ReasonLabel).join(" • ")}
        </div>
      )}
    </div>
  );
}

function areaHa(squareMetres: number | null) {
  return squareMetres == null ? "—" : (squareMetres / 10000).toFixed(2) + " ha";
}

function revisionValue(value: unknown): string | null {
  if (typeof value === "string" || typeof value === "boolean") return String(value);
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(3);
  if (Array.isArray(value) && value.every(item => typeof item === "string")) {
    return value.length ? value.map(p4ReasonLabel).join(" · ") : null;
  }
  return null;
}

type ScenarioEvent = { event_type: string; payload: Record<string, unknown> };

/** Audit 4E: SYNTHETIC M11 events whose effect on the P4 decision is computed by the drone API. */
function ScenarioEventControls({
  depotId, busy, gust, setGust, windLimit, setWindLimit, reserve, setReserve, send,
}: {
  depotId: string;
  busy: boolean;
  gust: number;
  setGust: (v: number) => void;
  windLimit: number;
  setWindLimit: (v: number) => void;
  reserve: number;
  setReserve: (v: number) => void;
  send: (event: ScenarioEvent) => Promise<void>;
}) {
  const row = (label: string, value: number, set: (v: number) => void, max: number, event: ScenarioEvent) => (
    <div className="flex flex-wrap items-center gap-2">
      <label className="flex items-center gap-2">
        {label}
        <input
          type="number"
          min={0}
          max={max}
          value={value}
          onChange={(e) => set(Number(e.target.value))}
          className="astro-well w-16 rounded px-1.5 py-0.5 font-mono text-white"
        />
      </label>
      <button
        type="button"
        disabled={busy}
        onClick={() => void send(event)}
        className="astro-well astro-hover rounded px-2 py-0.5 disabled:opacity-50"
      >
        Envoyer
      </button>
    </div>
  );
  return (
    <div className="astro-well space-y-2 rounded-lg p-2 text-xs text-white">
      <p className="font-light">
        Événements SYNTHÉTIQUES : chaque envoi crée une révision du scénario de l&apos;emprise et
        recalcule la décision P4 sous cette révision (dépôt {depotId}). Vent : flèche de la carte ;
        point chaud : bouton du panneau.
      </p>
      {row("Rafales (km/h)", gust, setGust, 540, { event_type: "GUST_CHANGE", payload: { gust_ms: gust / 3.6 } })}
      {row("Limite de vent du dépôt (km/h)", windLimit, setWindLimit, 360, {
        event_type: "DEPOT_WIND_LIMIT_CHANGE",
        payload: { depot_id: depotId, max_sustained_wind_ms: windLimit / 3.6 },
      })}
      {row("Réserve retour du dépôt (%)", reserve, setReserve, 99, {
        event_type: "DEPOT_OPERATIONAL_LIMIT_CHANGE",
        payload: { depot_id: depotId, return_reserve_fraction: reserve / 100 },
      })}
      <p className="text-white/70">
        Changement d&apos;emprise (INCIDENT_FOOTPRINT_CHANGE) : pas de contrôle, le cockpit n&apos;a pas
        d&apos;outil de dessin de géométrie.
      </p>
    </div>
  );
}
