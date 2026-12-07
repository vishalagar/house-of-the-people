"use client";

import { useState } from "react";
import { SittingLinks, Sittings, TopicsFile, nf, pct, useJson } from "../lib/data";

export default function TopicsView() {
  const { data, error } = useJson<TopicsFile>("/data/pilot/topics.json");
  const { data: sit } = useJson<Sittings>("/data/pilot/sittings.json");
  const [pick, setPick] = useState<number | null>(null);
  if (error) return <section className="wrap"><p>{error}</p></section>;
  if (!data) return <section className="wrap"><p className="lede">Loading pilot data…</p></section>;
  const topics = data.topics;
  const max = Math.max(...topics.map((t) => t.size), 1);
  const chosen = topics.find((t) => t.topic === pick) ?? topics[0];
  const total = topics.reduce((a, t) => a + t.size, 0);
  return (
    <section className="wrap stack">
      <div>
        <h1>{topics.length} topics fill the 16th Lok Sabha sample</h1>
        <p className="lede">
          Speeches grouped by the words they use (BERTopic on all-MiniLM-L6-v2), {nf.format(total)} speeches in
          all. Topic names are their most typical words, not labels we chose. Shares compare how much of each
          side’s own words went to a topic.
        </p>
      </div>
      <div className="grid2">
        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Topics by number of speeches</h3>
          <div className="bars">
            {topics.map((t) => (
              <button key={t.topic} className={`bar ${t.topic === chosen.topic ? "top" : ""}`}
                onClick={() => setPick(t.topic)} aria-pressed={t.topic === chosen.topic}
                style={{ background: "none", border: 0, padding: 0, font: "inherit", color: "inherit", textAlign: "left", cursor: "pointer" }}>
                <span>{t.words.slice(0, 3).join(", ")}</span>
                <span className="t"><i style={{ width: `${(t.size / max) * 100}%` }} /></span>
                <span className="v">{nf.format(t.size)}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="card">
          <h2>{chosen.words.slice(0, 3).join(", ")}</h2>
          <p className="src" style={{ marginTop: 6 }}>Typical words: {chosen.words.join(", ")}</p>
          <div className="kpis">
            <div className="stat"><b>{nf.format(chosen.size)}</b><span>speeches</span></div>
            <div className="stat"><b>{chosen.sitting_ids.length}</b><span>sittings</span></div>
            <div className="stat"><b>{chosen.gap_points === null ? "–" : `${chosen.gap_points > 0 ? "+" : ""}${chosen.gap_points.toFixed(1)}`}</b>
              <span>points, opposition minus government</span></div>
          </div>
          {chosen.government_share !== null && chosen.opposition_share !== null && (
            <div className="bars" style={{ margin: "6px 0 14px" }}>
              {(["government", "opposition"] as const).map((s) => {
                const v = s === "government" ? chosen.government_share! : chosen.opposition_share!;
                const top = Math.max(chosen.government_share!, chosen.opposition_share!, 0.0001);
                return (
                  <div key={s} className={`bar ${s === "government" ? "gov" : "opp"}`}>
                    <span>{s === "government" ? "Government" : "Opposition"}</span>
                    <span className="t"><i style={{ width: `${(v / top) * 100}%` }} /></span>
                    <span className="v">{pct(v)}</span>
                  </div>
                );
              })}
            </div>
          )}
          <h3>Sittings this topic was counted from</h3>
          {sit ? <SittingLinks ids={chosen.sitting_ids} sittings={sit.sittings} /> : <p className="src">Loading sittings…</p>}
          <p className="src">Built from {nf.format(chosen.speech_ids.length)} speeches. The official record holds the full text.</p>
        </div>
      </div>
      <p className="src">Pilot sample. 1960s topics are not built yet: the OCR text is still being re-read.</p>
    </section>
  );
}
