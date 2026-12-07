"use client";

import { useState } from "react";
import { LeadersFile, SittingLinks, Sittings, lsName, nf, useJson } from "../lib/data";

export default function LeadersView() {
  const { data, error } = useJson<LeadersFile>("/data/pilot/leaders.json");
  const { data: sit } = useJson<Sittings>("/data/pilot/sittings.json");
  const [key, setKey] = useState("16");
  const [pick, setPick] = useState<string | null>(null);
  if (error) return <section className="wrap"><p>{error}</p></section>;
  if (!data) return <section className="wrap"><p className="lede">Loading pilot data…</p></section>;
  const rows = data.lok_sabhas[key] ?? [];
  const max = Math.max(...rows.map((r) => r.words), 1);
  const chosen = rows.find((r) => r.key === pick) ?? rows[0];
  return (
    <section className="wrap stack">
      <div>
        <h1>Ministers by words spoken</h1>
        <p className="lede">
          Everyone seen answering as a minister in the sample, ranked by all the words they spoke there, whether as
          minister or as an MP. The darker part of each bar is words spoken under a minister’s title.
        </p>
        <div className="seg" style={{ marginTop: 14 }}>
          {Object.keys(data.lok_sabhas).sort((a, b) => +b - +a).map((k) => (
            <button key={k} className="btn" aria-pressed={k === key} onClick={() => { setKey(k); setPick(null); }}>
              {lsName(+k)}
            </button>
          ))}
        </div>
      </div>
      <div className="grid2">
        <div className="card">
          <div className="bars">
            {rows.map((r) => (
              <button key={r.key} className="bar" onClick={() => setPick(r.key)} aria-pressed={r.key === chosen?.key}
                style={{ background: r.key === chosen?.key ? "var(--band)" : "none", border: 0, padding: "2px 0", font: "inherit", color: "inherit", textAlign: "left", cursor: "pointer" }}>
                <span>{r.name}{r.pm ? " (PM)" : ""}</span>
                <span className="t" style={{ position: "relative" }}>
                  <i style={{ width: `${(r.words / max) * 100}%` }} />
                  <i style={{ position: "absolute", top: 0, left: 0, width: `${(r.minister_words / max) * 100}%`, background: "var(--gov)" }} />
                </span>
                <span className="v">{nf.format(r.words)}</span>
              </button>
            ))}
          </div>
          <div className="legend" style={{ marginTop: 12 }}>
            <span><i style={{ background: "var(--gov)" }} />as minister</span>
            <span><i style={{ background: "var(--s4)" }} />other speeches</span>
          </div>
        </div>
        {chosen && (
          <div className="card">
            <h2>{chosen.name}</h2>
            <div style={{ color: "var(--mute)", marginTop: 6 }}>
              {chosen.pm ? "Prime Minister · " : ""}{chosen.party ?? "Party unverified"}
            </div>
            <p className="src">Office as printed in the record: {chosen.office || "not read"}</p>
            <div className="kpis">
              <div className="stat"><b>{nf.format(chosen.words)}</b><span>words spoken</span></div>
              <div className="stat"><b>{nf.format(chosen.minister_words)}</b><span>as minister</span></div>
              <div className="stat"><b>{nf.format(chosen.speeches)}</b><span>speeches</span></div>
            </div>
            <h3>Sittings counted</h3>
            {sit ? <SittingLinks ids={chosen.sitting_ids} sittings={sit.sittings} /> : <p className="src">Loading sittings…</p>}
            <p className="src">{nf.format(chosen.speech_ids.length)} speech ids ship with this figure.</p>
          </div>
        )}
      </div>
      <p className="src">
        Pilot sample: only ministers who spoke in the sampled sittings appear. 1960s names come from provisional OCR.
      </p>
    </section>
  );
}
