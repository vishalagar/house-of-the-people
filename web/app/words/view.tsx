"use client";

import { useMemo, useState } from "react";
import { WordSittings, WordsFile, dateOf, nf, useJson, useWidth } from "../lib/data";
import { Sources, Status } from "../ui/common";

const COLORS = ["var(--acc)", "var(--gov)", "var(--opp)"];
const START = ["farmers", "pakistan", "water"];
const SIDES = ["Everyone", "Government", "Opposition"] as const;
type Row = WordsFile["words"][number];
type Year = WordsFile["years"][number];

const isEnglish = (w: string) => /^[ -~]+$/.test(w);
/** Too little text in a word's language makes a rate meaningless. */
const MIN_TEXT = 5000;
const rate = (r: Row, y: Year, i: number, side: number) => {
  const size = (isEnglish(r.w) ? y.english : y.hindi)[side];
  return size >= MIN_TEXT ? (r.n[i][side] / size) * 10000 : null;
};

/** Runs of consecutive years; a break in the run is a gap in what is processed. */
function runsOf(ys: Year[]): number[][] {
  const out: number[][] = [];
  ys.forEach((y, i) => {
    if (i && y.year === ys[i - 1].year + 1) out[out.length - 1].push(i);
    else out.push([i]);
  });
  return out;
}

function Chart({ ys, rows, side, year, onYear }: { ys: Year[]; rows: Row[]; side: number; year: number | null; onYear: (y: number) => void }) {
  const { ref, width: W } = useWidth<HTMLDivElement>();
  const H = 280, L = 8, R = 14, T = 26, B = 34;
  const first = ys[0].year, last = ys[ys.length - 1].year;
  const x = (y: number) => L + 10 + ((y - first) / Math.max(last - first, 1)) * (W - L - R - 20);
  const max = Math.max(0.1, ...rows.flatMap((r) => ys.map((y, i) => rate(r, y, i, side) ?? 0)));
  const y = (v: number) => H - B - (v / max) * (H - B - T);
  const runs = runsOf(ys);
  const step = W < 500 ? 10 : 5;
  return (
    <div ref={ref}>
      <svg width={W} height={H} style={{ display: "block", maxWidth: "100%" }} role="img" aria-label={`Uses per 10,000 words by year: ${rows.map((r) => r.w).join(", ")}`}>
        {runs.slice(1).map((run, k) => {
          const a = x(ys[runs[k][runs[k].length - 1]].year) + 6, b = x(ys[run[0]].year) - 6;
          return <g key={k}><rect x={a} y={T} width={Math.max(0, b - a)} height={H - B - T} fill="var(--band)" />
            {b - a > 90 && <text x={(a + b) / 2} y={(H - B + T) / 2} textAnchor="middle" fontSize="12" fill="var(--mute)">not processed yet</text>}</g>;
        })}
        <line x1={L} x2={W - R} y1={H - B} y2={H - B} stroke="var(--ink)" />
        <text x={L} y={14} fontSize="12" fill="var(--mute)">top of chart: {max.toFixed(1)} uses per 10,000 words</text>
        {Array.from({ length: last - first + 1 }, (_, i) => first + i).filter((v) => v % step === 0).map((v) => (
          <text key={v} x={x(v)} y={H - B + 18} fontSize="12" textAnchor="middle" fill="var(--mute)">{v}</text>
        ))}
        {year && <line x1={x(year)} x2={x(year)} y1={T} y2={H - B} stroke="var(--s4)" strokeDasharray="3 3" />}
        {rows.map((r, k) => runs.map((run) => (
          <path key={r.w + run[0]} fill="none" stroke={COLORS[k]} strokeWidth={2.5}
            d={run.filter((i) => rate(r, ys[i], i, side) !== null).map((i, j) => `${j ? "L" : "M"}${x(ys[i].year)},${y(rate(r, ys[i], i, side)!)}`).join("")} />
        )))}
        {rows.map((r, k) => ys.map((yr, i) => {
          const v = rate(r, yr, i, side);
          return v === null ? null : (
            <circle key={r.w + yr.year} cx={x(yr.year)} cy={y(v)} r={4} fill={yr.provisional ? "var(--card)" : COLORS[k]} stroke={COLORS[k]} strokeWidth={2} />
          );
        }))}
        {ys.map((yr, i) => (
          <rect key={yr.year} x={x(yr.year) - 9} y={T} width={18} height={H - T - 8} fill="transparent" style={{ cursor: "pointer" }} onClick={() => onYear(yr.year)}>
            <title>{`${yr.year}${yr.partial ? " (part of the year)" : ""}\n${rows.map((r) => `${r.w}: ${(rate(r, yr, i, side) ?? 0).toFixed(2)} per 10,000 words, ${r.n[i][side]} uses`).join("\n")}`}</title>
          </rect>
        ))}
      </svg>
    </div>
  );
}

function sittingsOf(file: WordSittings, word: string): string[] {
  const b = file.bits[word];
  if (!b) return [];
  const raw = atob(b);
  return file.sitting_ids.filter((_, i) => raw.charCodeAt(i >> 3) & (1 << (i & 7)));
}

export default function WordsView() {
  const { data, error } = useJson<WordsFile>("words.json");
  const { data: where } = useJson<WordSittings>("word_sittings.json");
  const [picked, setPicked] = useState<string[]>(START);
  const [query, setQuery] = useState("");
  const [side, setSide] = useState(0);
  const [year, setYear] = useState<number | null>(null);
  const index = useMemo(() => new Map((data?.words ?? []).map((r) => [r.w, r])), [data]);
  if (!data) return <Status error={error} />;
  const rows = picked.map((w) => index.get(w)).filter((r): r is Row => !!r);
  const q = query.trim().toLowerCase();
  const matches = q.length > 1 ? data.words.filter((r) => r.w.startsWith(q) && !picked.includes(r.w)).slice(0, 12) : [];
  const add = (w: string) => {
    if (index.has(w) && !picked.includes(w)) setPicked([...picked, w].slice(-3));
    setQuery("");
  };
  return (
    <section className="wrap stack">
      <div>
        <h1>How often a word was said</h1>
        <p className="lede">Uses per 10,000 words of the same language, spoken by MPs and ministers, {data.years[0].year} to {data.years.at(-1)!.year}. Compare up to three words. Tap a year for its sittings.</p>
      </div>
      <div className="card">
        <div className="cardhead">
          <form style={{ position: "relative" }} onSubmit={(e) => { e.preventDefault(); add(index.has(q) ? q : matches[0]?.w ?? ""); }}>
            <input className="field" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Add a word, e.g. railway" aria-label="Add a word" autoComplete="off" />
            {q.length > 1 && (
              <div className="suggest">
                {matches.map((r) => <button type="button" key={r.w} className="row" onClick={() => add(r.w)}>{r.w}</button>)}
                {!matches.length && <p className="src" style={{ padding: "4px 10px" }}>Not among the {nf.format(data.words.length)} most used words</p>}
              </div>
            )}
          </form>
          <div className="seg">
            {SIDES.map((s, i) => <button key={s} className="btn" aria-pressed={i === side} onClick={() => setSide(i)}>{s}</button>)}
          </div>
        </div>
        <div className="seg" style={{ marginBottom: 8 }}>
          {rows.map((r, k) => (
            <button key={r.w} className="btn small" onClick={() => setPicked(picked.filter((w) => w !== r.w))} aria-label={`Remove ${r.w}`}>
              <span style={{ color: COLORS[k] }}>●</span> {r.w} ×
            </button>
          ))}
        </div>
        {rows.length ? <Chart ys={data.years} rows={rows} side={side} year={year} onYear={setYear} /> : <p className="src">Add a word to draw its line.</p>}
        <p className="src">Hollow dots: text read from scans, so provisional. Shaded: years not processed yet.</p>
        <p className="src"><b>Compare across 2009 with care.</b> Before 2009 the record prints many Hindi speeches in English translation; from 2009 it prints them in Hindi. English words are counted against English text and Hindi words against Hindi text, but the speakers behind each are not the same.</p>
      </div>
      {rows.length > 0 && (
        <div className="card">
          <div className="cardhead">
            <h3>{year ? `Sittings in ${year}` : "Sittings"} using {rows.length > 1 ? "each word" : "it"}</h3>
            {year && <button className="btn small" onClick={() => setYear(null)}>All years</button>}
          </div>
          {rows.map((r) => {
            const ids = where ? sittingsOf(where, r.w).filter((id) => !year || dateOf(id).startsWith(String(year))) : [];
            return <div key={r.w} style={{ marginTop: 10 }}><b>{r.w}</b> <span className="src">{where ? `${nf.format(ids.length)} sittings` : "loading…"}</span><Sources key={`${r.w}${year}`} ids={ids} /></div>;
          })}
        </div>
      )}
    </section>
  );
}
