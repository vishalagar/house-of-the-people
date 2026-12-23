"use client";

import { useState } from "react";
import { Topic, nf, nice, ordinal, pct, topicLabel, useJson } from "../lib/data";
import { TopicLabel } from "../ui/ai";
import { EraNote, EraPicker, Sources, Status, useEra } from "../ui/common";

export default function TopicsView() {
  const { coverage, error, era, setEra } = useEra();
  const { data } = useJson<Topic[] | "none">(era ? `ls${era.lok_sabha}/topics.json` : null);
  const [pick, setPick] = useState<number | null>(null);
  if (!coverage || !era) return <Status error={error} />;
  const rows = Array.isArray(data) ? data.slice(0, 30) : [];
  const max = Math.max(...rows.map((t) => t.size), 1);
  const chosen = rows.find((t) => t.topic === pick) ?? rows[0];
  return (
    <section className="wrap stack">
      <div>
        <h1>{chosen ? `The largest topic of the ${ordinal(era.lok_sabha)} Lok Sabha: ${topicLabel(rows[0])}` : "Topics"}</h1>
        <p className="lede">English speeches of 50 words or more, grouped by meaning. The same topics are used for every Lok Sabha. Topic names are AI-written (marked AI-named) from each topic’s most typical words, which are shown with it; Vishal can correct any name.</p>
        <div style={{ marginTop: 14 }}><EraPicker coverage={coverage} era={era} setEra={(n) => { setEra(n); setPick(null); }} /></div>
        <EraNote era={era} />
      </div>
      {!chosen ? (
        <div className="card"><h3>Topics not built yet</h3><p className="src">Speeches of the {ordinal(era.lok_sabha)} Lok Sabha are not sorted into topics yet.</p></div>
      ) : (
        <div className="grid2">
          <div className="card bars">
            <h3>By number of speeches</h3>
            {rows.map((t, i) => (
              <button key={t.topic} className={`row bar${i ? "" : " top"}`} onClick={() => setPick(t.topic)} aria-pressed={t.topic === chosen.topic}>
                <span>{topicLabel(t)}</span><span className="t"><i style={{ width: `${(t.size / max) * 100}%` }} /></span><span className="v">{nf.format(t.size)}</span>
              </button>
            ))}
          </div>
          <div className="card">
            <h2><TopicLabel t={chosen} words={false} /></h2>
            <p className="src">Typical words: {chosen.words.map(nice).join(", ")}</p>
            {chosen.ai_named && <p className="src">The name was written by AI from these words and a few sample sentences; the numbers come from the speeches themselves.</p>}
            {era.sides_ready && chosen.government_share !== null && chosen.opposition_share !== null && (
              <div className="bars" style={{ margin: "14px 0" }}>
                {([["Government", chosen.government_share, "gov"], ["Opposition", chosen.opposition_share, "opp"]] as const).map(([n, v, c]) => (
                  <div key={n} className={`bar ${c}`}><span>{n}</span><span className="t"><i style={{ width: `${(v / Math.max(chosen.government_share!, chosen.opposition_share!, 0.0001)) * 100}%` }} /></span><span className="v">{pct(v)}</span></div>
                ))}
                <p className="src">Share of each side’s own words, among speeches with a topic.</p>
              </div>
            )}
            <h3>Sittings</h3>
            <Sources key={`${era.lok_sabha}-${chosen.topic}`} cited={chosen.speeches_by_sitting} />
          </div>
        </div>
      )}
    </section>
  );
}
