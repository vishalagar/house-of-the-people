"use client";

import { useMemo, useState } from "react";
import { MpFile, MpProfile, MpRow, nf, nice, ordinal, shardOf, topicName, useJson } from "../lib/data";
import { EraPicker, Sources, Status, useEra } from "../ui/common";
import { IndexCard, Longest, PersonTopics, Signature, roleOf } from "../ui/person";

function useMp(key: string | null, ls: number, shards: number): MpProfile | null {
  const { data } = useJson<Record<string, MpProfile>>(key ? `ls${ls}/mp-${shardOf(key, shards)}.json` : null);
  return (key && data?.[key]) || null;
}

function ByYear({ mp, other }: { mp: MpProfile; other: MpProfile | null }) {
  const ys = [...new Set([...Object.keys(mp.by_year), ...Object.keys(other?.by_year ?? {})])].sort();
  const max = Math.max(...ys.flatMap((y) => [mp.by_year[y] ?? 0, other?.by_year[y] ?? 0]), 1);
  const col = (y: string, m: MpProfile, c: string) => (
    <i key={m.key} title={`${m.name}, ${y}: ${nf.format(m.by_year[y] ?? 0)} words`} style={{ height: `${((m.by_year[y] ?? 0) / max) * 100}%`, background: c }} />
  );
  return (
    <>
      {other && <div className="legend"><span><i style={{ background: "var(--acc)" }} />{mp.name}</span><span><i style={{ background: "var(--s4)" }} />{other.name}</span></div>}
      <div className="years">{ys.map((y) => <div key={y}><div>{col(y, mp, "var(--acc)")}{other && col(y, other, "var(--s4)")}</div><span>{y}</span></div>)}</div>
    </>
  );
}

function Profile({ row, peers, shards }: { row: MpRow; peers: MpRow[]; shards: number }) {
  const [versus, setVersus] = useState("");
  const { error } = useJson<Record<string, MpProfile>>(`ls${row.ls}/mp-${shardOf(row.key, shards)}.json`);
  const mp = useMp(row.key, row.ls, shards), other = useMp(versus || null, row.ls, shards);
  if (!mp) return <p className="src">{error ?? "Loading…"}</p>;
  return (
    <div className="stack">
      <IndexCard mp={mp} other={other} role={`${roleOf(mp)} · ${ordinal(row.ls)} Lok Sabha`}>
        <label className="src">Compare with{" "}
          <select className="field" value={versus} onChange={(e) => setVersus(e.target.value)}>
            <option value="">nobody</option>
            {peers.filter((p) => p.key !== row.key).map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}
          </select>
        </label>
      </IndexCard>
      <div className="card"><h3>Words by year</h3><ByYear mp={mp} other={other} /></div>
      <div className="card"><h3>{mp.topics[0] ? `Spoke most on ${topicName(mp.topics[0].words)}` : "Topics"}</h3><PersonTopics key={mp.key + row.ls} mp={mp} /></div>
      {other && <div className="card"><h3>{other.name}: {other.topics[0] ? `most on ${topicName(other.topics[0].words)}` : "topics"}</h3><PersonTopics key={other.key} mp={other} /></div>}
      {mp.signature.length > 0 && <div className="card"><h3>“{nice(mp.signature[0].w)}” sets them apart the most</h3><Signature mp={mp} /></div>}
      <div className="card"><h3>Longest speeches</h3><Longest mp={mp} ls={row.ls} /><h3 style={{ marginTop: 18 }}>All sittings spoken in</h3><Sources cited={mp.speeches_by_sitting} /></div>
    </div>
  );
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
  const here = (r: MpRow[]) => r.find((m) => m.ls === era.lok_sabha);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const total = (r: MpRow[]) => r.reduce((s, m) => s + m.words, 0);
  const found = words.length
    ? [...people.values()].filter((r) => words.every((w) => `${r[0].name} ${r.map((m) => m.seat ?? "").join(" ")}`.toLowerCase().includes(w))).sort((a, b) => total(b) - total(a))
    : [...people.values()].filter(here).sort((a, b) => here(b)!.words - here(a)!.words);
  const list = found.slice(0, 25);
  const chosen = (key && people.get(key)) || list[0];
  const row = chosen && (here(chosen) ?? chosen.at(-1)!);
  const peers = row ? data.mps.filter((m) => m.ls === row.ls).sort((a, b) => a.name.localeCompare(b.name)) : [];
  return (
    <section className="wrap stack">
      <div>
        <h1>Find an MP</h1>
        <p className="lede">{nf.format(people.size)} MPs and ministers across {new Set(data.mps.map((m) => m.ls)).size} Lok Sabhas. Search by name or constituency, then compare two.</p>
        <input className="field search" value={q} onChange={(e) => { setQ(e.target.value); setKey(null); }} placeholder="e.g. Sushma, or Amethi" aria-label="Search MPs" />
        <div style={{ marginTop: 12 }}><EraPicker coverage={coverage} era={era} setEra={(n) => { setEra(n); if (!q) setKey(null); }} /></div>
      </div>
      <div className="side">
        <div className="card people">
          <h3 style={{ marginBottom: 8 }}>{words.length ? `${found.length} found` : `Most words, ${ordinal(era.lok_sabha)} Lok Sabha`}</h3>
          {list.map((r) => {
            const m = here(r) ?? r[r.length - 1];
            return (
              <button key={m.key} className="row" aria-pressed={m.key === row?.key} onClick={() => setKey(m.key)}>
                <b>{m.name}</b><small>{m.party === "UNVERIFIED" ? "" : `${m.party} · `}{nf.format(m.words)} words</small>
              </button>
            );
          })}
          {!list.length && <p className="src">No MP by that name or seat has spoken in the sittings read so far.</p>}
        </div>
        {row && (
          <div>
            {chosen.length > 1 && (
              <div className="seg" style={{ marginBottom: 12 }}>
                {chosen.map((m) => <button key={m.ls} className="btn small" aria-pressed={m.ls === row.ls} onClick={() => { setKey(m.key); setEra(m.ls); }}>{ordinal(m.ls)} Lok Sabha</button>)}
              </div>
            )}
            <Profile key={row.key + row.ls} row={row} peers={peers} shards={data.shards} />
          </div>
        )}
      </div>
    </section>
  );
}
