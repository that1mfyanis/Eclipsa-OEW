"use client";

import { useEffect, useState } from "react";
import { DroneApi, type BaselineStatus } from "@/services/droneApi";

const titles: Record<string, string> = {
  accepted_null_counts: "Champs manquants parmi les lignes retenues",
  accepted_quality_flags: "Indicateurs de qualité des lignes retenues",
  counts: "Bilan par collection",
  duplicate_reasons: "Motifs des doublons",
  event_categories: "Catégories des événements",
  event_geometry_types: "Géométries des événements",
  file_counts: "Bilan par fichier",
  raw_field_issues: "Anomalies des données sources",
  time_range: "Période de la base",
  time_ranges: "Périodes par collection",
  weather_locations: "Points de la grille météo",
  schema_version: "Version du schéma",
};

function ReportValue({ value }: { value: unknown }) {
  if (value == null) return <>Inconnu</>;
  if (typeof value !== "object") return <>{String(value)}</>;
  const entries = Object.entries(value);
  if (!entries.length) return <>Aucune entrée</>;
  return <dl className="ml-2">{entries.map(([name, item]) => (
    <div key={name}>
      <dt className="font-medium">{titles[name] ?? name.replaceAll("_", " ")}</dt>
      <dd className="ml-2"><ReportValue value={item} /></dd>
    </div>
  ))}</dl>;
}

function Report() {
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    DroneApi.baselineQuality().then(data => {
      if (active) setReport(data.report);
    }).catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);
  if (!report) return <p>{failed ? "Rapport indisponible" : "Chargement du rapport…"}</p>;
  return <div>{Object.entries(report).map(([key, value]) => (
    <details key={key}><summary>{titles[key] ?? key}</summary><ReportValue value={value} /></details>
  ))}</div>;
}

function QuarantinePage({ collection, kind, offset, onOffset }: {
  collection: string; kind: string; offset: number; onOffset: (offset: number) => void;
}) {
  const [page, setPage] = useState<Awaited<ReturnType<typeof DroneApi.quarantinePage>> | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    DroneApi.quarantinePage(collection, kind, offset).then(data => {
      if (active) setPage(data);
    }).catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [collection, kind, offset]);
  if (!page) return <p>{failed ? "Quarantaine indisponible" : "Chargement des lignes…"}</p>;
  if (!page.total) return <p>Aucune ligne écartée dans cette catégorie</p>;
  return <>
    <p>{offset + 1}–{offset + page.items.length} / {page.total}</p>
    <ul>{page.items.map(row => <li key={row.provenance.row} className="my-1">
      {row.provenance.file}, ligne {row.provenance.row} · {row.reason ?? row.reasons?.join(", ") ?? "motif inconnu"}
      {row.first_row != null && ` · ligne conservée ${row.first_row}`}
    </li>)}</ul>
    <div className="flex justify-between">
      <button disabled={offset === 0} onClick={() => onOffset(Math.max(0, offset - 10))}>Précédent</button>
      <button disabled={offset + page.items.length >= page.total} onClick={() => onOffset(offset + 10)}>Suivant</button>
    </div>
  </>;
}

export function BaselineQualityDetails({ status }: { status: BaselineStatus }) {
  const [open, setOpen] = useState(false);
  const choices = Object.entries(status.quarantine).flatMap(([collection, kinds]) =>
    Object.keys(kinds).map(kind => ({ collection, kind })));
  const [index, setIndex] = useState(0);
  const [offset, setOffset] = useState(0);
  const selected = choices[index];
  return <details className="my-2 text-xs" onToggle={e => setOpen(e.currentTarget.open)}>
    <summary>Qualité et quarantaine M0</summary>
    {open && <div className="max-h-72 overflow-auto p-1">
      <Report />
      {selected && <>
        <label>Quarantaine <select className="bg-[#080D1B]" value={index} onChange={e => {
          setIndex(Number(e.target.value)); setOffset(0);
        }}>{choices.map(({ collection, kind }, i) =>
          <option key={collection + kind} value={i}>{collection} · {kind === "duplicates" ? "doublons" : "rejets"}</option>
        )}</select></label>
        <QuarantinePage key={[selected.collection, selected.kind, offset].join("/")} {...selected} offset={offset} onOffset={setOffset} />
      </>}
    </div>}
  </details>;
}
