"use client";

import { useMemo, useState } from "react";
import { MpFile, MpProfile, MpRow, dateOf, nf, ordinal, partyName, sittingOfSpeech, useJson } from "../lib/data";
import { EraPicker, Sources, Status, useEra } from "../ui/common";

const shardOf = (key: string, n: number) => [...new TextEncoder().encode(key)].reduce((a, b) => a + b, 0) % n;

function Profile({ row, shards }: { row: MpRow; shards: number }) {
  const { data, error } = useJson<Record<string, MpProfile>>(`ls${row.ls}/mp-${shardOf(row.key, shards)}.json`);
  const mp = data?.[row.key];
  if (!mp) return <p className="src">{error ?? "Loading…"}</p>;
  const ys = Object.entries(mp.by_year);
  const max = Math.max(...ys.map(([, v]) => v), 1);
  return (
    <>
      <p className="src">{partyName(mp.party)}{mp.constituency ? `, ${mp.constituency}` : row.key.startsWith("RS") ? ", minister from the Rajya Sabha" : ""}</p>
      <div className="kpis">
        <div className="stat"><b>{nf.format(mp.words)}</b><span>words</span></div>
        <div className="stat"><b>{nf.format(mp.speeches)}</b><span>speeches</span></div>
        <div className="stat"><b>{nf.format(mp.sittings)}</b><span>sittings spoken in</span></div>
      </div>
      <h3>Words by year</h3>
      <div className="bars" style={{ margin: "10px 0 18px" }}>
        {ys.map(([y, v]) => <div key={y} className="bar top"><span>{y}</span><span className="t"><i style={{ width: `${(v / max) * 100}%` }} /></span><span className="v">{nf.format(v)}</span></div>)}
      </div>
      <h3>Longest speeches</h3>
      <Longest mp={mp} ls={row.ls} />
      <h3 style={{ marginTop: 18 }}>All sittings spoken in</h3>
      <Sources cited={mp.speeches_by_sitting} />
    </>
  );
}

function Longest({ mp, ls }: { mp: MpProfile; ls: number }) {
  const { data } = useJson<Record<string, { url: string }>>(`ls${ls}/sittings.json`);
  return mp.longest.slice(0, 8).map((s) => {
    const sit = sittingOfSpeech(s.id);
    return (
      <div key={s.id} className="speech">
        <time>{dateOf(sit)}</time>
        <div>{s.title ?? "Debate title not read"}<small>{nf.format(s.words)} words · speech {Number(s.id.slice(-4))}</small></div>
        <a href={data?.[sit]?.url} target="_blank" rel="noreferrer">Record ↗</a>
      </div>
    );
  });
}

export default function MpsView() {
  const { coverage, error, era, setEra } = useEra();
  const { data } = useJson<MpFile>("mps.json");
  const [q, setQ] = useState("");
  const [key, setKey] = useState<string | null>(null);
  const people = useMemo(() => {
    const by = new Map<string, MpRow[]>();
    (data?.mps ?? []).forEach((m) => by.set(m.key, [...(by.get(m.key) ?? []), m]));
    return by;
  }, [data]);
  if (!coverage || !era || !data) return <Status error={error} />;
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const list = words.length
    ? [...people.values()].filter((r) => words.every((w) => `${r[0].name} ${r.map((m) => m.seat ?? "").join(" ")}`.toLowerCase().includes(w)))
        .sort((a, b) => b.reduce((s, m) => s + m.words, 0) - a.reduce((s, m) => s + m.words, 0)).slice(0, 30)
    : [...people.values()].filter((r) => r.some((m) => m.ls === era.lok_sabha))
        .sort((a, b) => b.find((m) => m.ls === era.lok_sabha)!.words - a.find((m) => m.ls === era.lok_sabha)!.words).slice(0, 30);
  const chosen = (key && people.get(key)) || list[0];
  const row = chosen?.find((m) => m.ls === era.lok_sabha) ?? chosen?.at(-1);
  return (
    <section className="wrap stack">
      <div>
        <h1>Find an MP</h1>
        <p className="lede">{nf.format(people.size)} MPs and ministers across {new Set(data.mps.map((m) => m.ls)).size} Lok Sabhas. Search by name or constituency.</p>
        <input className="field" style={{ marginTop: 14, width: "100%", maxWidth: 420 }} value={q} onChange={(e) => { setQ(e.target.value); setKey(null); }} placeholder="e.g. Sushma, or Amethi" aria-label="Search MPs" />
        <div style={{ marginTop: 12 }}><EraPicker coverage={coverage} era={era} setEra={(n) => { setEra(n); if (!q) setKey(null); }} /></div>
      </div>
      <div className="grid2">
        <div className="card">
          <h3 style={{ marginBottom: 8 }}>{words.length ? `${list.length} found` : `Most words in the ${ordinal(era.lok_sabha)} Lok Sabha`}</h3>
          {list.map((r) => {
            const m = r.find((x) => x.ls === era.lok_sabha) ?? r[r.length - 1];
            return (
              <button key={m.key} className="row" aria-pressed={m.key === row?.key} onClick={() => setKey(m.key)}>
                <b>{m.name}</b> <span className="src">{m.party === "UNVERIFIED" ? "" : `${m.party} · `}{r.map((x) => ordinal(x.ls)).join(", ")} · {nf.format(m.words)} words</span>
              </button>
            );
          })}
          {!list.length && <p className="src">No MP by that name has spoken in the sittings processed so far.</p>}
        </div>
        {row && chosen && (
          <div className="card">
            <h2>{row.name}</h2>
            <div className="seg" style={{ marginTop: 10 }}>
              {chosen.map((m) => <button key={m.ls} className="btn small" aria-pressed={m.ls === row.ls} onClick={() => { setKey(m.key); setEra(m.ls); }}>{ordinal(m.ls)} Lok Sabha</button>)}
            </div>
            <Profile key={row.key + row.ls} row={row} shards={data.shards} />
          </div>
        )}
      </div>
    </section>
  );
}
