"use client";

import { useEffect, useState } from "react";
import { Cited, Coverage, CoverageFile, SittingMap, dateOf, lsOf, ordinal, useJson, years } from "../lib/data";

const FIRST = 24;

/** Links to the official record of the sittings a figure was counted from. */
export function Sources({ ids, cited }: { ids?: string[]; cited?: Cited }) {
  const list = ids ?? Object.keys(cited ?? {});
  const [all, setAll] = useState(false);
  const eras = [...new Set(list.map(lsOf))];
  return (
    <div className="ids">
      {eras.map((ls) => (
        <EraLinks key={ls} ls={ls} cited={cited}
          ids={(all ? list : list.slice(0, FIRST)).filter((i) => lsOf(i) === ls)} />
      ))}
      {list.length > FIRST && (
        <button className="btn small" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${list.length} sittings`}</button>
      )}
    </div>
  );
}

function EraLinks({ ls, ids, cited }: { ls: number; ids: string[]; cited?: Cited }) {
  const { data } = useJson<SittingMap>(`ls${ls}/sittings.json`);
  return ids.map((id) => (
    <a key={id} href={data?.[id]?.url} target="_blank" rel="noreferrer"
      title={cited?.[id] ? `Speeches ${cited[id]} of this sitting` : undefined}>{dateOf(id)}</a>
  ));
}

export function Status({ error }: { error: string | null }) {
  return <section className="wrap"><p className="lede">{error ?? "Loading…"}</p></section>;
}

/** The Lok Sabha being looked at, kept between pages. */
export function useEra(): { coverage: CoverageFile | null; error: string | null; era: Coverage | null; setEra: (n: number) => void } {
  const { data, error } = useJson<CoverageFile>("coverage.json");
  const [pick, setPick] = useState<number | null>(null);
  useEffect(() => {
    const saved = Number(localStorage.getItem("era"));
    if (saved) setPick(saved);
  }, []);
  const loaded = data?.lok_sabhas.filter((c) => c.status !== "not_loaded") ?? [];
  const era = loaded.find((c) => c.lok_sabha === pick) ?? loaded.find((c) => c.lok_sabha === 16) ?? loaded.at(-1) ?? null;
  return { coverage: data, error, era, setEra: (n) => { localStorage.setItem("era", String(n)); setPick(n); } };
}

export function EraPicker({ coverage, era, setEra }: { coverage: CoverageFile; era: Coverage; setEra: (n: number) => void }) {
  return (
    <div className="seg" role="group" aria-label="Lok Sabha">
      {coverage.lok_sabhas.filter((c) => c.status !== "not_loaded").map((c) => (
        <button key={c.lok_sabha} className="btn" aria-pressed={c.lok_sabha === era.lok_sabha} onClick={() => setEra(c.lok_sabha)}>
          {ordinal(c.lok_sabha)} <span className="soft">{years(c)}{c.status === "partial" ? " · part" : ""}</span>
        </button>
      ))}
    </div>
  );
}

/** What to know about the numbers of one Lok Sabha. */
export function EraNote({ era }: { era: Coverage }) {
  const bits = [
    era.status === "partial" ? `${era.processed} of ${era.total} sittings processed so far` : `all ${era.total} sittings processed`,
    era.provisional ? `text read from scans${era.text === "re-read scans" ? " (read again with newer OCR)" : ""}, so counts are provisional` : "text from digital documents",
    era.needs_review ? `${era.needs_review} party dates still to be checked` : "",
  ].filter(Boolean);
  return <p className="src">{ordinal(era.lok_sabha)} Lok Sabha: {bits.join("; ")}.</p>;
}

export function NotLinked({ era }: { era: Coverage }) {
  return (
    <div className="card">
      <h3>Not yet linked</h3>
      <p className="src">Speeches of the {ordinal(era.lok_sabha)} Lok Sabha are not matched to MPs and parties yet. The Words and Coverage pages already include it.</p>
    </div>
  );
}

/** Banner text comes from coverage.json, so it stays true as more is processed. */
export function Banner() {
  const { data } = useJson<CoverageFile>("coverage.json");
  if (!data) return <span>Loading coverage…</span>;
  const done = data.lok_sabhas.reduce((a, c) => a + c.processed, 0);
  const total = data.lok_sabhas.reduce((a, c) => a + c.total, 0);
  const n = data.lok_sabhas.filter((c) => c.status !== "not_loaded").length;
  return (
    <span>
      <b>Work in progress.</b> {done.toLocaleString("en-IN")} of {total.toLocaleString("en-IN")} sittings processed,
      from {n} of 18 Lok Sabhas. Numbers will change as more are added. <a href="/coverage">What is included</a>
    </span>
  );
}
