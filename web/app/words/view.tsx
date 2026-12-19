"use client";

import { useMemo, useState } from "react";
import { CoverageFile, WordSittings, WordsFile, dateOf, nf, nice, useJson } from "../lib/data";
import { Sources, Status } from "../ui/common";
import { ChartCard, DataTable, TimeChart } from "../ui/timechart";

const COLORS = ["var(--acc)", "var(--gov)", "var(--opp)", "var(--c4)", "var(--mute)"];
const START = ["farmers", "pakistan", "water", "unemployment"];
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

function sittingsOf(file: WordSittings, word: string): string[] {
  const b = file.bits[word];
  if (!b) return [];
  const raw = atob(b);
  return file.sitting_ids.filter((_, i) => raw.charCodeAt(i >> 3) & (1 << (i & 7)));
}

export default function WordsView() {
  const { data, error } = useJson<WordsFile>("words.json");
  const { data: cover } = useJson<CoverageFile>("coverage.json");
  const { data: where } = useJson<WordSittings>("word_sittings.json");
  const [picked, setPicked] = useState<string[]>(START);
  const [query, setQuery] = useState("");
  const [side, setSide] = useState(0);
  const [year, setYear] = useState<number | null>(null);
  const index = useMemo(() => new Map((data?.words ?? []).map((r) => [r.w, r])), [data]);
  if (!data || !cover) return <Status error={error} />;
  const rows = picked.map((w) => index.get(w)).filter((r): r is Row => !!r);
  const q = query.trim().toLowerCase();
  const matches = q.length > 1 ? data.words.filter((r) => r.w.startsWith(q) && !picked.includes(r.w)).slice(0, 12) : [];
  const add = (w: string) => {
    if (index.has(w) && !picked.includes(w)) setPicked([...picked, w].slice(-5));
    setQuery("");
  };
  const ys = data.years;
  const series = rows.map((r, k) => ({ name: nice(r.w), color: COLORS[k], values: ys.map((y, i) => rate(r, y, i, side)) }));
  const first = series[0]?.values.reduce<number>((a, v, i) => ((v ?? -1) > (series[0].values[a] ?? -1) ? i : a), 0) ?? 0;
  const per = (v: number) => v.toFixed(v < 10 ? 1 : 0);
  const title = rows.length ? `“${nice(rows[0].w)}” peaked in ${ys[first].year}, at ${per(series[0].values[first] ?? 0)} uses per 10,000 words` : "Compare how often words are used";
  return (
    <section className="wrap stack">
      <div>
        <h1>{title}</h1>
        <p className="lede">Uses per 10,000 words of the same language, spoken by MPs and ministers. Compare up to five words, in English or हिन्दी. Click a year for its sittings.</p>
      </div>
      <ChartCard title={side ? `${SIDES[side]} benches only` : "Everyone in the House"}
        table={<DataTable head={["Year", ...rows.map((r) => r.w)]} rows={ys.map((y, i) => [y.year, ...series.map((s) => (s.values[i] === null ? "–" : s.values[i]!.toFixed(2)))])} />}
        note={<>Hollow dots: text read from scans, so provisional. <b>Compare across 2009 with care:</b> before it the record prints many Hindi speeches in English translation, from 2009 it prints them in Hindi. English words are counted against English text and Hindi words against Hindi text, but the speakers behind each are not the same.</>}>
        <div className="wordbar">
          <form style={{ position: "relative" }} onSubmit={(e) => { e.preventDefault(); add(index.has(q) ? q : matches[0]?.w ?? ""); }}>
            <input className="field" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Add a word, e.g. railway" aria-label="Add a word" autoComplete="off" />
            {q.length > 1 && (
              <div className="suggest">
                {matches.map((r) => <button type="button" key={r.w} className="row" onClick={() => add(r.w)}>{r.w}</button>)}
                {!matches.length && <p className="src" style={{ padding: "4px 10px" }}>Not among the {nf.format(data.words.length)} most used words</p>}
              </div>
            )}
          </form>
          <div className="seg">{SIDES.map((s, i) => <button key={s} className="btn" aria-pressed={i === side} onClick={() => setSide(i)}>{s}</button>)}</div>
        </div>
        <div className="chips">
          {rows.map((r, k) => (
            <button key={r.w} className="chip" style={{ borderColor: COLORS[k] }} onClick={() => setPicked(picked.filter((w) => w !== r.w))} aria-label={`Remove ${r.w}`}>
              <i style={{ background: COLORS[k] }} />{nice(r.w)} <span>×</span>
            </button>
          ))}
        </div>
        {rows.length ? <TimeChart label={title} years={ys.map((y) => y.year)} series={series} eras={cover.lok_sabhas} format={per} height={400} year={year} onYear={setYear} provisional={ys.map((y) => y.provisional)} />
          : <p className="src">Add a word to draw its curve.</p>}
      </ChartCard>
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
