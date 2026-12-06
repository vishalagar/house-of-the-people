"use client";

import { useMemo, useState } from "react";
import { Mp, lsName, nf, useJson } from "../lib/data";

type MpsFile = { note: string; mps: Mp[] };

function byYear(mp: Mp): { year: string; words: number }[] {
  const totals = new Map<string, number>();
  mp.speech_list.forEach((s) => totals.set(s.date.slice(0, 4), (totals.get(s.date.slice(0, 4)) ?? 0) + s.words));
  return [...totals.entries()].sort().map(([year, words]) => ({ year, words }));
}

function Profile({ mp, other }: { mp: Mp; other: Mp | null }) {
  const k = (label: string, a: number, b?: number) => (
    <div className="stat"><b>{nf.format(a)}</b><span>{label}{other && b !== undefined ? ` · vs ${nf.format(b)}` : ""}</span></div>
  );
  const topicMax = Math.max(...mp.topics.map((t) => t.words), 1);
  const years = byYear(mp);
  const yearMax = Math.max(...years.map((y) => y.words), 1);
  return (
    <div className="grid2">
      <div className="card">
        <h2>{mp.name}</h2>
        <div style={{ color: "var(--mute)", marginTop: 6 }}>
          {mp.party === "UNVERIFIED" ? "Party at the time unverified" : mp.party}
          {mp.constituency ? `, ${mp.constituency}` : ""} · {lsName(mp.lok_sabha)}
        </div>
        <div className="kpis">
          {k("words spoken", mp.words, other?.words)}
          {k("speeches", mp.speeches, other?.speeches)}
          {k("sittings with a speech", mp.sittings, other?.sittings)}
        </div>
        <h3>Words in their 40 longest speeches, by year</h3>
        <div className="bars" style={{ marginTop: 10 }}>
          {years.map((y) => (
            <div key={y.year} className="bar">
              <span>{y.year}</span>
              <span className="t"><i style={{ width: `${(y.words / yearMax) * 100}%`, background: "var(--acc)" }} /></span>
              <span className="v">{nf.format(y.words)}</span>
            </div>
          ))}
        </div>
        {mp.provisional && <p className="src">1960s figures come from provisional OCR.</p>}
      </div>
      <div className="card">
        <h3>Topics raised</h3>
        {mp.topics.length ? (
          <div className="bars" style={{ margin: "12px 0 20px" }}>
            {mp.topics.map((t, i) => (
              <div key={t.topic} className={`bar ${i ? "" : "top"}`}>
                <span>{t.label_words.join(", ")}</span>
                <span className="t"><i style={{ width: `${(t.words / topicMax) * 100}%` }} /></span>
                <span className="v">{nf.format(t.words)}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="src">Topics are built for the 16th Lok Sabha only in this pilot.</p>
        )}
        <h3>Longest speeches</h3>
        <div>
          {mp.speech_list.slice(0, 12).map((s) => (
            <div key={s.speech_id} className="speech">
              <time>{s.date}</time>
              <div>{s.title ?? (mp.provisional ? "Debate title not read yet (OCR)" : "Debate title not found")}<small>{nf.format(s.words)} words · {s.speech_id}</small></div>
              <a href={s.url} target="_blank" rel="noreferrer">Open record ↗</a>
            </div>
          ))}
        </div>
        <p className="src">Totals count {nf.format(mp.speech_ids.length)} speeches; the official record holds the full text.</p>
      </div>
    </div>
  );
}

export default function MpsView() {
  const { data, error } = useJson<MpsFile>("/data/pilot/mps.json");
  const [pick, setPick] = useState(0);
  const [cmp, setCmp] = useState(-1);
  const mps = useMemo(() => data?.mps ?? [], [data]);
  if (error) return <section className="wrap"><p>{error}</p></section>;
  if (!data) return <section className="wrap"><p className="lede">Loading pilot data…</p></section>;
  const mp = mps[pick];
  const other = cmp >= 0 ? mps[cmp] : null;
  const label = (m: Mp) => `${m.name} (${m.lok_sabha === 3 ? "3rd" : "16th"} LS, ${m.party})`;
  return (
    <section className="wrap stack">
      <div>
        <h1>{mp.name} spoke {nf.format(mp.words)} words in {mp.sittings} sittings of the {mp.lok_sabha === 3 ? "3rd" : "16th"} Lok Sabha sample</h1>
        <p className="lede">The 25 MPs who spoke most in each Lok Sabha sample, counted from linked speeches only.</p>
      </div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <select className="field" aria-label="Choose an MP" value={pick} onChange={(e) => setPick(+e.target.value)}>
          {mps.map((m, i) => <option key={m.key + m.lok_sabha} value={i}>{label(m)}</option>)}
        </select>
        <label style={{ fontSize: 15, color: "var(--mute)" }}>
          Compare with{" "}
          <select className="field" aria-label="Compare with" value={cmp} onChange={(e) => setCmp(+e.target.value)}>
            <option value={-1}>Nobody</option>
            {mps.map((m, i) => <option key={m.key + m.lok_sabha} value={i}>{label(m)}</option>)}
          </select>
        </label>
      </div>
      <Profile mp={mp} other={other} />
    </section>
  );
}
