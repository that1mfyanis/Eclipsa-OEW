"use client";

// Audit 4F: M22 on the website, the smallest addition (one Intel card). Advisory and simulated only:
// no dispatch, no real ambulance command. Missing information stays unknown, and SYNTHETIC data is labelled.

import React, { useEffect, useState } from "react";
import { Ambulance } from "lucide-react";
import { formatDateTimeUtc, formatFlightDuration } from "@/lib/utils";
import {
  M22Api,
  M22_DEMO_INCIDENT,
  m22ExposureLabel,
  m22Words,
  type M22Assessment,
  type M22IncidentHospitals,
} from "@/services/m22Api";

export function MedicalResponseCard({ incidentId, online }: { incidentId: string | null; online: boolean }) {
  const [near, setNear] = useState<{ id: string; data: M22IncidentHospitals | string } | null>(null);
  const [demo, setDemo] = useState<M22Assessment | string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!online || !incidentId) return;
    let cancelled = false;
    M22Api.incidentHospitals(incidentId)
      .then((data) => { if (!cancelled) setNear({ id: incidentId, data }); })
      .catch((error: unknown) => {
        if (!cancelled) setNear({ id: incidentId, data: error instanceof Error ? error.message : "indisponible" });
      });
    return () => { cancelled = true; };
  }, [incidentId, online]);

  const current = near && near.id === incidentId ? near.data : null;

  return (
    <div className="astro-glass rounded-xl p-4 font-mono text-[11px] text-white">
      <div className="mb-2 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-[#F6D583]">
        <Ambulance className="h-3.5 w-3.5 text-[#38BDF8]" />
        <span>Accès médical (M22, consultatif)</span>
      </div>
      {!online ? (
        <p>API drone hors ligne : M22 indisponible</p>
      ) : !incidentId ? (
        <p>Aucune emprise sélectionnée</p>
      ) : current === null ? (
        <p>Lecture M22…</p>
      ) : typeof current === "string" ? (
        <p>M22 ne connaît pas {incidentId} : {current}</p>
      ) : (
        <div className="space-y-1">
          <p>
            {incidentId} • prévision {m22Words(current.forecast.status)}
            {current.forecast.provider ? ` (${current.forecast.provider}, ${current.forecast.data_classification ?? "?"})` : ""}
            {current.forecast.horizon_end ? ` jusqu'à ${formatDateTimeUtc(current.forecast.horizon_end)}` : ""}
          </p>
          <p>
            Établissements : jeu {current.hospital_dataset.classification} ({current.hospital_dataset.records}) •{" "}
            {current.hospitals.length} dans {Math.round(current.search_radius_m / 1000)} km
          </p>
          {current.hospitals.length === 0 && (
            <p className="text-[#FCD34D]">
              Aucun établissement connu près de cette emprise : M22 n&apos;a que le monde de démonstration
              SYNTHÉTIQUE (pas de données réelles d&apos;hôpitaux ni de routes pour cette zone).
            </p>
          )}
          <ul className="space-y-0.5">
            {current.hospitals.map((h) => (
              <li key={h.hospital.hospital_id}>
                {h.hospital.name} ({h.hospital.record_classification}) •{" "}
                {h.distance_to_perimeter_m !== null ? `${(h.distance_to_perimeter_m / 1000).toFixed(1)} km` : "distance inconnue"} •{" "}
                {m22ExposureLabel(h.exposure_status)} • état {h.hospital.operational_status.value ?? "inconnu"} ({m22Words(h.hospital.operational_status.status)})
              </li>
            ))}
          </ul>
          {current.incident_flags.length > 0 && (
            <p className="text-white/70">{current.incident_flags.map(m22Words).join(" • ")}</p>
          )}
        </div>
      )}

      <div className="mt-3 space-y-1 border-t border-white/10 pt-2">
        <button
          type="button"
          disabled={!online || busy}
          onClick={async () => {
            setBusy(true);
            try {
              setDemo(await M22Api.createAssessment(M22_DEMO_INCIDENT));
            } catch (error) {
              setDemo(error instanceof Error ? error.message : "Évaluation indisponible");
            } finally {
              setBusy(false);
            }
          }}
          className="astro-well astro-hover rounded px-2 py-0.5 disabled:opacity-50"
        >
          Évaluation de démonstration ({M22_DEMO_INCIDENT}, SYNTHÉTIQUE)
        </button>
        {typeof demo === "string" && <p>{demo}</p>}
        {demo && typeof demo !== "string" && (
          <div className="space-y-1">
            <p>
              {demo.assessment_id} r{demo.revision} • {m22Words(demo.status)} • {demo.data_classification} • au{" "}
              {formatDateTimeUtc(demo.as_of)}
              {demo.human_assessment_required ? " • évaluation humaine requise" : ""}
            </p>
            <p>
              Points de rassemblement : {m22Words(demo.staging_status)} ({demo.staging_candidates.length})
            </p>
            <p className="font-medium">Hôpital → point de rassemblement (classement M22, sans pondération)</p>
            <ol className="space-y-0.5">
              {demo.dispatch_ranking.slice(0, 5).map((o) => (
                <li key={o.option_id}>
                  {o.rank}. {o.hospital_id ?? "?"} → {o.staging_id ?? "?"} • {m22Words(o.classification)} •{" "}
                  {o.duration_s !== null ? formatFlightDuration(o.duration_s) : "durée inconnue"} •{" "}
                  {o.distance_m !== null ? `${(o.distance_m / 1000).toFixed(1)} km` : "distance inconnue"} •{" "}
                  {m22Words(o.route_status)}
                  {o.verified.length ? ` • vérifié : ${o.verified.map(m22Words).join(", ")}` : ""}
                </li>
              ))}
            </ol>
            {demo.missing_information.length > 0 && (
              <p className="text-[#FCD34D]">Manquant : {demo.missing_information.map(m22Words).join(" • ")}</p>
            )}
            <p className="text-white/70">{demo.disclaimer}</p>
          </div>
        )}
      </div>
    </div>
  );
}
