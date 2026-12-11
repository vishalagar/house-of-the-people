"use client";

import { useState } from "react";
import { Leader, nf, ordinal, partyName, useJson } from "../lib/data";
import { EraNote, EraPicker, NotLinked, Sources, Status, useEra } from "../ui/common";

export default function LeadersView() {
  const { coverage, error, era, setEra } = useEra();
  const { data } = useJson<Leader[]>(era?.linked_ready ? `ls${era.lok_sabha}/leaders.json` : null);
  const [pick, setPick] = useState<string | null>(null);
  if (!coverage || !era) return <Status error={error} />;
  const rows = data ?? [];
  const max = Math.max(...rows.map((r) => r.words), 1);
  const chosen = rows.find((r) => r.key === pick) ?? rows[0];
  return (
    <section className="wrap stack">
      <div>
        <h1>{rows[0] ? `${rows[0].name} spoke the most of any minister in the ${ordinal(era.lok_sabha)} Lok Sabha` : "Ministers by words spoken"}</h1>
        <p className="lede">Everyone seen answering as a minister, by all the words they spoke in that Lok Sabha. The blue part was spoken under a minister’s title.</p>
        <div style={{ marginTop: 14 }}><EraPicker coverage={coverage} era={era} setEra={(n) => { setEra(n); setPick(null); }} /></div>
        <EraNote era={era} />
      </div>
      {!era.linked_ready ? <NotLinked era={era} /> : !chosen ? <p className="src">Loading…</p> : (
        <div className="grid2">
          <div className="card bars">
            {rows.map((r) => (
              <button key={r.key} className="row bar" onClick={() => setPick(r.key)} aria-pressed={r.key === chosen.key}>
                <span>{r.name}{r.pm ? " (PM)" : ""}</span>
                <span className="t" style={{ position: "relative" }}>
                  <i style={{ width: `${(r.words / max) * 100}%` }} />
                  <i style={{ position: "absolute", top: 0, left: 0, width: `${(r.minister_words / max) * 100}%`, background: "var(--gov)" }} />
                </span>
                <span className="v">{nf.format(r.words)}</span>
              </button>
            ))}
          </div>
          <div className="card">
            <h2>{chosen.name}</h2>
            <p className="src">{partyName(chosen.party)}{chosen.pm ? ", Prime Minister" : ""}. Office in the record: {chosen.office || "not read"}</p>
            <div className="kpis">
              <div className="stat"><b>{nf.format(chosen.words)}</b><span>words</span></div>
              <div className="stat"><b>{nf.format(chosen.minister_words)}</b><span>under a minister’s title</span></div>
              <div className="stat"><b>{nf.format(chosen.speeches)}</b><span>speeches</span></div>
            </div>
            <h3>Sittings</h3>
            <Sources key={chosen.key + era.lok_sabha} cited={chosen.speeches_by_sitting} />
          </div>
        </div>
      )}
    </section>
  );
}
