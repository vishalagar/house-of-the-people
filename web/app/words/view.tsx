"use client";

import { useMemo, useState } from "react";
import { SittingLinks, Sittings, WordRow, WordsFile, nf, useJson } from "../lib/data";

const COLORS = ["var(--acc)", "var(--gov)", "var(--opp)"];
const START = ["railway", "development", "food"];
type Side = "both" | "government" | "opposition";

function rate(row: WordRow, i: number, side: Side, tokens: [number, number]): number {
  const [g, o] = row.n[i];
  const [tg, to] = tokens;
  if (side === "government") return tg ? (g / tg) * 10000 : 0;
  if (side === "opposition") return to ? (o / to) * 10000 : 0;
  return tg + to ? ((g + o) / (tg + to)) * 10000 : 0;
}

function Chart({ data, rows, side, onYear }: { data: WordsFile; rows: WordRow[]; side: Side; onYear: (y: string) => void }) {
  const W = 760, H = 260, P = 34;
  const ys = data.years;
  const gapAt = ys.findIndex((y, i) => i > 0 && y.lok_sabha !== ys[i - 1].lok_sabha);
  const slots = ys.length + (gapAt > 0 ? 1 : 0);
  const x = (i: number) => P + ((i + (gapAt > 0 && i >= gapAt ? 1 : 0)) / Math.max(slots - 1, 1)) * (W - 2 * P);
  const vals = rows.flatMap((r) => ys.map((y, i) => rate(r, i, side, y.tokens)));
  const max = Math.max(...vals, 0.1);
  const y = (v: number) => H - P - (v / max) * (H - 2 * P);
  const line = (r: WordRow, from: number, to: number) =>
    ys.slice(from, to).map((yr, k) => `${k ? "L" : "M"}${x(from + k)},${y(rate(r, from + k, side, yr.tokens))}`).join("");
  const runs = gapAt > 0 ? [[0, gapAt], [gapAt, ys.length]] : [[0, ys.length]];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img"
      aria-label={`Uses per 10,000 words, by year: ${rows.map((r) => r.w).join(", ")}`}>
      {gapAt > 0 && (
        <rect x={x(gapAt - 1) + 6} y={P - 10} width={x(gapAt) - x(gapAt - 1) - 12} height={H - 2 * P + 10} fill="var(--band)" />
      )}
      <line x1={P} x2={W - P} y1={H - P} y2={H - P} stroke="var(--ink)" />
      <text x={P} y={P - 16} fontSize="12" fill="var(--mute)">{max.toFixed(1)} per 10,000 words</text>
      {ys.map((yr, i) => (
        <g key={yr.year} onClick={() => onYear(yr.year)} style={{ cursor: "pointer" }}>
          <rect x={x(i) - 14} y={P} width={28} height={H - 2 * P} fill="transparent" />
          <text x={x(i)} y={H - P + 16} fontSize="12" textAnchor="middle" fill="var(--mute)">
            {yr.year}{yr.provisional ? "*" : ""}
          </text>
        </g>
      ))}
      {rows.map((r, k) => (
        <g key={r.w}>
          {runs.map(([a, b]) => <path key={a} d={line(r, a, b)} fill="none" stroke={COLORS[k]} strokeWidth={2.5} />)}
          {ys.map((yr, i) => (
            <circle key={yr.year} cx={x(i)} cy={y(rate(r, i, side, yr.tokens))} r={3.5} fill={COLORS[k]}>
              <title>{`${r.w}, ${yr.year}: ${rate(r, i, side, yr.tokens).toFixed(2)} per 10,000 words (${r.n[i][0]} government, ${r.n[i][1]} opposition uses)`}</title>
            </circle>
          ))}
        </g>
      ))}
    </svg>
  );
}

export default function WordsView() {
  const { data, error } = useJson<WordsFile>("/data/pilot/words.json");
  const { data: sit } = useJson<Sittings>("/data/pilot/sittings.json");
  const [picked, setPicked] = useState<string[]>(START);
  const [query, setQuery] = useState("");
  const [side, setSide] = useState<Side>("both");
  const [year, setYear] = useState<string | null>(null);
  const index = useMemo(() => new Map((data?.words ?? []).map((r) => [r.w, r])), [data]);
  if (error) return <section className="wrap"><p>{error}</p></section>;
  if (!data) return <section className="wrap"><p className="lede">Loading pilot data…</p></section>;
  const rows = picked.map((w) => index.get(w)).filter((r): r is WordRow => !!r);
  const add = (w: string) => {
    const t = w.trim().toLowerCase();
    if (index.has(t) && !picked.includes(t)) setPicked([...picked, t].slice(-3));
    setQuery("");
  };
  const yearSittings = (r: WordRow) =>
    r.s.map((i) => data.sitting_ids[i]).filter((id) => !year || sit?.sittings[id]?.date.startsWith(year)).sort();
  return (
    <section className="wrap stack">
      <div>
        <h1>How often a word was said, year by year</h1>
        <p className="lede">
          Uses per 10,000 words spoken by government and opposition MPs, in the sampled sittings of the 3rd
          (1962–66) and 16th (2014–19) Lok Sabhas. Compare up to three words; click a year to see the sittings.
        </p>
      </div>
      <div className="card">
        <div className="cardhead">
          <form onSubmit={(e) => { e.preventDefault(); add(query); }} style={{ display: "flex", gap: 8 }}>
            <input className="field" list="vocab" value={query} onChange={(e) => setQuery(e.target.value)}
              placeholder="Add a word, e.g. railway" aria-label="Add a word" />
            <datalist id="vocab">
              {query.length > 1 && data.words.filter((r) => r.w.startsWith(query.toLowerCase())).slice(0, 30)
                .map((r) => <option key={r.w} value={r.w} />)}
            </datalist>
            <button className="btn" type="submit">Add</button>
          </form>
          <div className="seg">
            {(["both", "government", "opposition"] as Side[]).map((s) => (
              <button key={s} className="btn" aria-pressed={s === side} onClick={() => setSide(s)}>
                {s === "both" ? "Both sides" : s === "government" ? "Government" : "Opposition"}
              </button>
            ))}
          </div>
        </div>
        <div className="legend" style={{ marginBottom: 8 }}>
          {rows.map((r, k) => (
            <button key={r.w} className="btn" onClick={() => setPicked(picked.filter((w) => w !== r.w))} title="Remove">
              <i style={{ background: COLORS[k] }} />{r.w} ×
            </button>
          ))}
        </div>
        <Chart data={data} rows={rows} side={side} onYear={setYear} />
        <p className="src">
          * 1960s counts come from provisional OCR and will change after the re-read. The shaded band marks the
          48-year gap the pilot does not cover. Vocabulary: the {nf.format(data.words.length)} most used words in English and Hindi.
        </p>
      </div>
      {rows.length > 0 && (
        <div className="card">
          <h3>Sittings{year ? ` in ${year}` : ""} that used {rows.map((r) => `“${r.w}”`).join(", ")}</h3>
          {rows.map((r) => (
            <div key={r.w} style={{ marginTop: 10 }}>
              <b>{r.w}</b>
              {sit ? <SittingLinks ids={yearSittings(r)} sittings={sit.sittings} /> : <p className="src">Loading…</p>}
            </div>
          ))}
          {year && <button className="btn" style={{ marginTop: 10 }} onClick={() => setYear(null)}>Show all years</button>}
        </div>
      )}
    </section>
  );
}
