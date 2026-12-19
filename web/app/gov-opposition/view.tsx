"use client";

import { GovOpp, nf, ordinal, partyName, pct, useJson, useWidth } from "../lib/data";
import { EraNote, EraPicker, NotLinked, Sources, Status, useEra } from "../ui/common";
import { useState } from "react";

function Shares({ rows, picked, onPick }: { rows: GovOpp["sittings"]; picked: string | null; onPick: (id: string) => void }) {
  const { ref, width } = useWidth<HTMLDivElement>();
  const H = 160, w = width / rows.length;
  return (
    <div ref={ref}>
      <svg width={width} height={H} style={{ display: "block", maxWidth: "100%" }} role="img" aria-label="Government share of words in each sitting">
        {rows.map((s, i) => {
          const g = (s.government_share ?? 0) * H;
          return (
            <g key={s.sitting_id} onClick={() => onPick(s.sitting_id)} style={{ cursor: "pointer" }}>
              <title>{`${s.date}: government ${pct(s.government_share ?? 0)}, opposition ${pct(1 - (s.government_share ?? 0))}`}</title>
              <rect x={i * w} y={0} width={w + 0.3} height={H - g} fill="var(--opp)" opacity={picked && picked !== s.sitting_id ? 0.5 : 1} />
              <rect x={i * w} y={H - g} width={w + 0.3} height={g} fill="var(--gov)" opacity={picked && picked !== s.sitting_id ? 0.5 : 1} />
            </g>
          );
        })}
        <line x1={0} x2={width} y1={H / 2} y2={H / 2} stroke="var(--bg)" strokeDasharray="4 4" />
      </svg>
      <div className="axis"><span>{rows[0]?.date}</span><span>dashed line: half</span><span>{rows.at(-1)?.date}</span></div>
    </div>
  );
}

export default function GovOppView() {
  const { coverage, error, era, setEra } = useEra();
  const { data } = useJson<GovOpp>(era?.sides_ready ? `ls${era.lok_sabha}/gov_opp.json` : null);
  const [picked, setPicked] = useState<string | null>(null);
  const [word, setWord] = useState<string | null>(null);
  const [party, setParty] = useState<string | null>(null);
  if (!coverage || !era) return <Status error={error} />;
  const rows = data?.sittings.filter((s) => s.government_share !== null) ?? [];
  const sit = rows.find((s) => s.sitting_id === picked);
  const sig = data?.signature_words ?? [];
  const max = Math.max(...sig.map((w) => w.z), 1);
  const parties = [...(data?.party_share ?? [])].filter((p) => p.mps >= 5).sort((a, b) => b.words - a.words).slice(0, 12);
  const chosenWord = sig.find((w) => `${w.side}${w.word}` === word);
  const chosenParty = parties.find((p) => p.party === party);
  return (
    <section className="wrap stack">
      <div>
        <h1>{era.government_share != null ? `Government MPs spoke ${pct(era.government_share)} of party words in the ${ordinal(era.lok_sabha)} Lok Sabha` : "Government and opposition"}</h1>
        <p className="lede">Share in the middle sitting. Each party’s side is set by the date of the sitting, so a party that changes sides changes here too.</p>
        <div style={{ marginTop: 14 }}><EraPicker coverage={coverage} era={era} setEra={(n) => { setEra(n); setPicked(null); setWord(null); setParty(null); }} /></div>
        <EraNote era={era} />
      </div>
      {!era.sides_ready ? <NotLinked era={era} /> : !data ? <p className="src">Loading…</p> : (
        <>
          <div className="card">
            <div className="cardhead"><h3>Every sitting, oldest to newest</h3>
              <div className="legend"><span><i style={{ background: "var(--opp)", height: 12 }} />opposition</span><span><i style={{ background: "var(--gov)", height: 12 }} />government</span></div></div>
            <Shares rows={rows} picked={picked} onPick={setPicked} />
            {sit && <p className="src"><b>{sit.date}</b>: government {nf.format(sit.government_words)} words (speeches {sit.government_seqs || "none"}); opposition {nf.format(sit.opposition_words)} words (speeches {sit.opposition_seqs || "none"}). <Sources ids={[sit.sitting_id]} /></p>}
          </div>
          <div className="card">
            <h3>Words one side used more than the other</h3>
            <p className="src" style={{ marginTop: 4 }}>English speeches. The score compares both sides’ use of a word (weighted log-odds). Tap a word for its sittings.</p>
            <div className="grid2" style={{ marginTop: 12 }}>
              {(["government", "opposition"] as const).map((s) => (
                <div key={s}>
                  <b>{s === "government" ? "Government" : "Opposition"}</b>
                  {sig.filter((w) => w.side === s).map((w) => (
                    <button key={w.word} className={`row bar ${s === "government" ? "gov" : "opp"}`} aria-pressed={word === s + w.word} onClick={() => setWord(s + w.word)}>
                      <span>{w.word}</span><span className="t"><i style={{ width: `${(w.z / max) * 100}%` }} /></span><span className="v">{nf.format(w.count)}×</span>
                    </button>
                  ))}
                </div>
              ))}
            </div>
            {chosenWord && <div style={{ marginTop: 10 }}><b>“{chosenWord.word}”</b>, {chosenWord.side}, score {chosenWord.z.toFixed(1)}<Sources key={word} ids={chosenWord.sitting_ids} /></div>}
          </div>
          <div className="card">
            <h3>Words per MP, by party</h3>
            <p className="src" style={{ marginTop: 4 }}>Up to 12 parties with five or more MPs, those that spoke most first, with words divided by the seats they won. Includes ministers.</p>
            <div className="bars" style={{ marginTop: 10 }}>
              {parties.map((p) => (
                <button key={p.party} className="row bar" aria-pressed={party === p.party} onClick={() => setParty(p.party)}>
                  <span>{partyName(p.party)}{p.mps ? ` (${p.mps})` : ""}</span>
                  <span className="t"><i style={{ width: `${((p.words_per_mp ?? 0) / Math.max(...parties.map((x) => x.words_per_mp ?? 0), 1)) * 100}%` }} /></span>
                  <span className="v">{p.words_per_mp ? nf.format(Math.round(p.words_per_mp)) : "–"}</span>
                </button>
              ))}
            </div>
            {chosenParty && <div style={{ marginTop: 10 }}><b>{partyName(chosenParty.party)}</b>: {nf.format(chosenParty.words)} words in {nf.format(chosenParty.speeches)} speeches, {pct(chosenParty.share_of_words)} of all words<Sources key={party} ids={chosenParty.sitting_ids} /></div>}
          </div>
        </>
      )}
    </section>
  );
}
