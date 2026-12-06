"use client";

import { useState } from "react";
import { GapRow, GovOpp, LokSabha, Sitting, lsName, nf, pct, useJson } from "../lib/data";

const LS_KEYS = ["16", "3"];

function SittingLinks({ ids, sittings }: { ids: string[]; sittings: Record<string, Sitting> }) {
  return (
    <div className="ids">
      {ids.map((id) => (
        <a key={id} href={sittings[id]?.url} target="_blank" rel="noreferrer">
          {sittings[id]?.date ?? id}
        </a>
      ))}
    </div>
  );
}

const sittingOf = (speechId: string) => speechId.split("-").slice(0, 4).join("-");

function GapRows({ rows, sittings }: { rows: GapRow[]; sittings: Record<string, Sitting> }) {
  const [open, setOpen] = useState<number | null>(null);
  const max = Math.max(...rows.map((r) => Math.abs(r.gap_points)), 1);
  const picked = rows.find((r) => r.topic === open);
  const pickedSittings = picked
    ? [...new Set([...picked.government_speech_ids, ...picked.opposition_speech_ids].map(sittingOf))].sort()
    : [];
  return (
    <>
      <div className="divhead">
        <span>Topic (top words)</span>
        <span>Government spent more of its words</span>
        <span>Opposition spent more →</span>
        <span style={{ textAlign: "right" }}>Gap</span>
      </div>
      {rows.map((r) => (
        <button key={r.topic} className="div" aria-pressed={open === r.topic}
          onClick={() => setOpen(open === r.topic ? null : r.topic)}
          title="Show the sittings this row was counted from">
          <span>{r.words.slice(0, 3).join(", ")}</span>
          <span className="l">{r.gap_points < 0 && <i style={{ width: `${(-r.gap_points / max) * 100}%` }} />}</span>
          <span className="r">{r.gap_points > 0 && <i style={{ width: `${(r.gap_points / max) * 100}%` }} />}</span>
          <span className="v">{r.gap_points > 0 ? "+" : ""}{r.gap_points.toFixed(1)}</span>
        </button>
      ))}
      {picked && (
        <div className="src">
          “{picked.words.slice(0, 3).join(", ")}”: {pct(picked.government_share)} of government words
          ({picked.government_speech_ids.length} speeches), {pct(picked.opposition_share)} of opposition
          words ({picked.opposition_speech_ids.length} speeches). Sittings:
          <SittingLinks ids={pickedSittings} sittings={sittings} />
        </div>
      )}
    </>
  );
}

function SittingShares({ ls, sittings }: { ls: LokSabha; sittings: Record<string, Sitting> }) {
  const rows = ls.sittings.filter((s) => s.government_share !== null);
  return (
    <>
      <div className="cols" role="img" aria-label="Government share of words, per sitting">
        {rows.map((s) => (
          <a key={s.sitting_id} href={sittings[s.sitting_id]?.url} target="_blank" rel="noreferrer"
            title={`${s.date}: government ${pct(s.government_share ?? 0)} of words (${s.government_speech_ids.length} speeches), opposition ${s.opposition_speech_ids.length} speeches`}>
            <span style={{ height: `${(1 - (s.government_share ?? 0)) * 100}%`, background: "var(--opp)" }} />
            <span style={{ height: `${(s.government_share ?? 0) * 100}%`, background: "var(--gov)" }} />
          </a>
        ))}
      </div>
      <div className="axis"><span>{rows[0]?.date}</span><span>{rows.at(-1)?.date}</span></div>
    </>
  );
}

function SignatureWords({ ls }: { ls: LokSabha }) {
  const side = (s: string) => ls.signature_words.filter((w) => w.side === s).slice(0, 12);
  const max = Math.max(...ls.signature_words.map((w) => w.z), 1);
  return (
    <div className="grid2">
      {(["government", "opposition"] as const).map((s) => (
        <div key={s}>
          <h3 style={{ marginBottom: 10 }}>{s === "government" ? "Government benches" : "Opposition benches"}</h3>
          <div className="bars">
            {side(s).map((w) => (
              <div key={w.word} className={`bar ${s === "government" ? "gov" : "opp"}`}
                title={`z = ${w.z}; used ${nf.format(w.count)} times; ${w.sitting_ids.length} sittings`}>
                <span>{w.word}</span>
                <span className="t"><i style={{ width: `${(w.z / max) * 100}%` }} /></span>
                <span className="v">{w.z.toFixed(1)}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function headline(key: string, ls: LokSabha): string {
  const g = ls.topic_gap;
  if (g.length) {
    const gov = g[0], opp = g.at(-1)!;
    return `In the 16th Lok Sabha sample, the opposition gave ${opp.gap_points.toFixed(1)} points more of its words to “${opp.words[0]}”; the government ${(-gov.gap_points).toFixed(1)} points more to “${gov.words[0]}”`;
  }
  const shares = ls.sittings.map((s) => s.government_share).filter((v): v is number => v !== null).sort();
  const med = shares[Math.floor(shares.length / 2)] ?? 0;
  return `In the ${key === "3" ? "3rd" : "16th"} Lok Sabha sample, government MPs spoke ${pct(med)} of party words in the median sitting`;
}

export default function GovOppView() {
  const { data, error } = useJson<GovOpp>("/data/pilot/gov_opp.json");
  const [key, setKey] = useState("16");
  if (error) return <section className="wrap"><p>{error}</p></section>;
  if (!data) return <section className="wrap"><p className="lede">Loading pilot data…</p></section>;
  const ls = data.lok_sabhas[key];
  return (
    <section className="wrap stack">
      <div>
        <div className="seg" role="group" aria-label="Lok Sabha">
          {LS_KEYS.map((k) => (
            <button key={k} className="btn" aria-pressed={k === key} onClick={() => setKey(k)}>{lsName(+k)}</button>
          ))}
        </div>
        <h1 style={{ marginTop: 16 }}>{headline(key, ls)}</h1>
        {ls.provisional && <p className="lede">1960s text is provisional OCR; party at the time is unverified for about a third of words.</p>}
      </div>

      <div className="card">
        <div className="cardhead"><h2>Which topics each side spent its words on</h2></div>
        {ls.topic_gap.length ? (
          <GapRows rows={ls.topic_gap} sittings={data.sittings} />
        ) : (
          <p className="lede">Topics are built for the 16th Lok Sabha only in this pilot. The 1960s OCR is re-read before topic modelling.</p>
        )}
        <p className="src">Share of each side&apos;s own speaking words per topic (BERTopic on English speeches), so
          larger parties don&apos;t win by size. Gap in percentage points. Side is set per sitting date from
          data/party_status. Click a row for the sittings it was counted from.</p>
      </div>

      <div className="card">
        <div className="cardhead"><h2>Government share of party speaking, sitting by sitting</h2></div>
        <div className="legend"><span><i style={{ background: "var(--gov)" }} />Government benches</span><span><i style={{ background: "var(--opp)" }} />Opposition benches</span></div>
        <SittingShares ls={ls} sittings={data.sittings} />
        <p className="src">Each column is one sitting; click it for the official record. The chair, officers and MPs whose
          party at the time is unverified are left out.</p>
      </div>

      <div className="card">
        <div className="cardhead"><h2>Words that set each side apart</h2></div>
        <SignatureWords ls={ls} />
        <p className="src">Weighted log-odds with an informative prior (Monroe, Colaresi and Quinn 2008) on English
          speeches; papers laid and cut motions left out. Bar length is the z-score.</p>
      </div>

      <div className="card">
        <div className="cardhead"><h2>Words per MP, by party</h2></div>
        <div className="bars">
          {ls.party_share.filter((p) => p.words_per_mp !== null && p.mps >= 3).slice(0, 12).map((p, i, arr) => (
            <div key={p.party} className={`bar ${i ? "" : "top"}`} title={`${p.mps} MPs, ${nf.format(p.words)} words, ${p.sitting_ids.length} sittings`}>
              <span>{p.party}</span>
              <span className="t"><i style={{ width: `${((p.words_per_mp ?? 0) / Math.max(...arr.map((x) => x.words_per_mp ?? 0))) * 100}%` }} /></span>
              <span className="v">{nf.format(Math.round(p.words_per_mp ?? 0))}</span>
            </div>
          ))}
        </div>
        <p className="src">Words spoken in the sample divided by the party&apos;s seats in that Lok Sabha (TCPD). Parties with
          at least 3 MPs. Unverified party: {pct(ls.party_share.find((p) => p.party === "UNVERIFIED")?.share_of_words ?? 0)} of words.</p>
      </div>
    </section>
  );
}
