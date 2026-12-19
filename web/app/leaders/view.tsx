"use client";

import { useState } from "react";
import { Leader, MpFile, MpProfile, nf, nice, ordinal, partyName, shardOf, topicName, useJson } from "../lib/data";
import { EraNote, EraPicker, NotLinked, Sources, Status, useEra } from "../ui/common";
import { IndexCard, PersonTopics, Signature } from "../ui/person";

export default function LeadersView() {
  const { coverage, error, era, setEra } = useEra();
  const { data } = useJson<Leader[]>(era?.linked_ready ? `ls${era.lok_sabha}/leaders.json` : null);
  const { data: index } = useJson<MpFile>("mps.json");
  const [pick, setPick] = useState<string | null>(null);
  const rows = data ?? [];
  const chosen = rows.find((r) => r.key === pick) ?? rows[0];
  const { data: shard } = useJson<Record<string, MpProfile>>(chosen && index && era ? `ls${era.lok_sabha}/mp-${shardOf(chosen.key, index.shards)}.json` : null);
  if (!coverage || !era) return <Status error={error} />;
  const max = Math.max(...rows.map((r) => r.words), 1);
  const mp = chosen && shard?.[chosen.key];
  return (
    <section className="wrap stack">
      <div>
        <h1>{rows[0] ? `${rows[0].name} spoke the most of any minister in the ${ordinal(era.lok_sabha)} Lok Sabha` : "Ministers by words spoken"}</h1>
        <p className="lede">Every word each minister spoke in the House while holding office.</p>
        <div style={{ marginTop: 14 }}><EraPicker coverage={coverage} era={era} setEra={(n) => { setEra(n); setPick(null); }} /></div>
        <EraNote era={era} />
      </div>
      {!era.linked_ready ? <NotLinked era={era} /> : !chosen ? <p className="src">Loading…</p> : (
        <div className="grid2" style={{ alignItems: "start" }}>
          <div className="card bars">
            <h3>Words spoken while a minister</h3>
            {rows.map((r, i) => (
              <button key={r.key} className={`row bar${i ? "" : " top"}`} onClick={() => setPick(r.key)} aria-pressed={r.key === chosen.key}>
                <span>{r.name}{r.pm ? " (PM)" : ""}</span><span className="t"><i style={{ width: `${(r.words / max) * 100}%` }} /></span><span className="v">{nf.format(r.words)}</span>
              </button>
            ))}
            <p className="src">Dates in office come from TCPD’s list of ministers (1990–2021). For other years, from the first to the last day the record gives them a minister’s title.</p>
          </div>
          <div className="stack">
            {mp ? (
              <>
                <IndexCard mp={{ ...mp, words: chosen.words, speeches: chosen.speeches, sittings: Object.keys(chosen.speeches_by_sitting).length }}
                  role={`${chosen.pm ? "Prime Minister · " : ""}${partyName(chosen.party)} · ${chosen.office || "office not read"}`} />
                <div className="card"><h3>{mp.topics[0] ? `Spoke most on ${topicName(mp.topics[0].words)}` : "Topics"}</h3><PersonTopics key={mp.key + era.lok_sabha} mp={mp} /></div>
                {mp.signature.length > 0 && <div className="card"><h3>“{nice(mp.signature[0].w)}” sets them apart the most</h3><Signature mp={mp} /></div>}
              </>
            ) : <p className="src">Loading…</p>}
            <div className="card"><h3>Sittings spoken in as minister</h3><Sources key={chosen.key + era.lok_sabha} cited={chosen.speeches_by_sitting} /></div>
          </div>
        </div>
      )}
    </section>
  );
}
