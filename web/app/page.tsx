"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Coverage, CoverageFile, Story, dateOf, nf, pct, topicName, useJson } from "./lib/data";
import { Sources, Status } from "./ui/common";
import { River } from "./ui/river";
import { ChartCard, DataTable, TimeChart, eraName } from "./ui/timechart";
import { Timeline } from "./ui/timeline";

type Chapter = Story["chapters"][number];
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
/** The years actually read, not the whole term. */
const span = (c: Coverage) => {
  const a = c.from?.slice(0, 4), b = c.to?.slice(0, 4);
  return `${a}–${c.end ? b?.slice(2) : "now"}`;
};

function Step({ ch, era, on, i }: { ch: Chapter; era: Coverage; on: boolean; i: number }) {
  return (
    <div className={`step${on ? " on" : ""}`} data-i={i}>
      <div className="card">
        <div className="yrs">{span(era)}{era.status === "partial" ? ` · ${era.processed} of ${era.total} sittings` : ""}</div>
        <h3 className="big">{eraName(era)}</h3>
        {ch.words && ch.share !== undefined && ch.usual !== undefined && (
          <p><b>{ch.name ?? cap(topicName(ch.words))}</b>{ch.ai_named && <span className="ai">AI-named</span>} took {pct(ch.share)} of the words spoken on a subject, against {pct(ch.usual)} across all Lok Sabhas read so far.</p>
        )}
        {era.government_share != null && <p>In the middle sitting, government MPs spoke {pct(era.government_share, 0)} of party words.</p>}
        {ch.quote && (
          <blockquote className="quote">“{ch.quote.text}”
            <small>{ch.quote.name}, {ch.quote.date} · <a href={ch.quote.url} target="_blank" rel="noreferrer">Open the record ↗</a></small>
          </blockquote>
        )}
      </div>
    </div>
  );
}

function Scrolly({ story, rows }: { story: Story; rows: Coverage[] }) {
  const steps = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState(0);
  const [pick, setPick] = useState<{ topic: number; year: number } | null>(null);
  const [tall, setTall] = useState(440);
  useEffect(() => {
    const size = () => setTall(innerWidth <= 900 ? Math.max(170, Math.round(innerHeight * 0.27)) : Math.max(260, Math.min(470, innerHeight - 300)));
    size();
    addEventListener("resize", size);
    const io = new IntersectionObserver((es) => es.forEach((e) => {
      if (e.isIntersecting) setAt(Number((e.target as HTMLElement).dataset.i));
    }), { rootMargin: "-55% 0px -35% 0px" });
    steps.current?.querySelectorAll(".step").forEach((s) => io.observe(s));
    return () => { io.disconnect(); removeEventListener("resize", size); };
  }, []);
  const ch = story.chapters[at], era = rows.find((c) => c.lok_sabha === ch.lok_sabha)!;
  const river = story.river;
  const t = river?.topics.find((x) => x.topic === ch.topic);
  const inEra = river?.years.map((y, i) => ({ y, i })).filter(({ y }) => y >= era.start && y <= (era.end ?? 2030)) ?? [];
  const best = t && inEra.length ? inEra.reduce((a, b) => (t.share[b.i] > t.share[a.i] ? b : a)) : null;
  const picked = pick && river ? river.topics.find((x) => x.topic === pick.topic) : null;
  const gov = story.years.map((y) => y.government_share);
  return (
    <>
      <div className="scrolly">
        <div className="steps" ref={steps}>
          {story.chapters.map((c, i) => <Step key={c.lok_sabha} ch={c} era={rows.find((r) => r.lok_sabha === c.lok_sabha)!} on={i === at} i={i} />)}
        </div>
        <div className="sticky">
          <div className="card">
            <h2 className="rivertitle">{t && best ? `${t.name ?? cap(topicName(t.words, 2))} reached ${pct(t.share[best.i])} of subject words in ${best.y}` : `${eraName(era)}: government share of party words`}</h2>
            {river ? <River river={river} eras={rows} topic={ch.topic ?? null} active={era.lok_sabha} height={tall} onPick={(topic, year) => setPick({ topic, year })} />
              : <TimeChart label="Government share by year" years={story.years.map((y) => y.year)} eras={rows} format={(v) => pct(v, 0)} height={tall} area series={[{ name: "Government", color: "var(--gov)", values: gov }]} />}
            <p className="src wide">The {river?.topics.length ?? 0} largest topics in English speeches, as shares of each year’s words on a subject. Topic names were written by AI from each topic’s most typical words. <a href="#explore">Skip to explore ↓</a></p>
          </div>
        </div>
      </div>
      {picked && pick && river && (
        <div className="card">
          <h3>{picked.name ?? cap(topicName(picked.words))} in {pick.year}</h3>
          <Sources key={`${pick.topic}${pick.year}`} ids={picked.sitting_ids[river.years.indexOf(pick.year)]} />
        </div>
      )}
      <p className="src">Each chapter takes the topic that stands furthest above its average across Lok Sabhas. Quotes are chosen by rule: the short sentence using most of that topic’s typical words.</p>
    </>
  );
}

const short = (v: number) => (v >= 1000 ? `${Math.round(v / 1000)}k` : nf.format(Math.round(v)));

function Trends({ story, rows }: { story: Story; rows: Coverage[] }) {
  const [pick, setPick] = useState<number | null>(null);
  const ys = story.years, yr = ys.map((y) => y.year);
  const scans = yr.map((y) => y < 2009);
  const now = rows.at(-1)!;
  const peak = (k: "speeches" | "words") => ys.reduce((a, y) => (y[k] > a[k] ? y : a));
  const low = (k: "speeches" | "words") => ys.reduce((a, y) => (y[k] < a[k] ? y : a));
  const charts = [
    { key: "government_share" as const, title: `Government MPs spoke ${pct(now.government_share ?? 0, 0)} of party words in the middle sitting since ${now.start}`, color: "var(--gov)", format: (v: number) => pct(v, 0), head: "Government share" },
    { key: "speeches" as const, title: `The middle sitting ran to ${nf.format(peak("speeches").speeches)} speeches in ${peak("speeches").year} and ${nf.format(low("speeches").speeches)} in ${low("speeches").year}`, color: "var(--c4)", format: short, head: "Speeches per sitting" },
    { key: "words" as const, title: `The middle sitting heard ${short(peak("words").words)} words in ${peak("words").year} and ${short(low("words").words)} in ${low("words").year}`, color: "var(--opp)", format: short, head: "Words per sitting" },
  ];
  const chosen = ys.find((y) => y.year === pick);
  return (
    <div className="stack">
      <div className="trends">
        {charts.map((c) => (
          <ChartCard key={c.key} title={c.title} note={c.key === "government_share" ? "Independents and the chair are left out." : "Every turn by an MP or minister counts, however short."}
            table={<DataTable head={["Year", c.head]} rows={ys.map((y) => [y.year, y[c.key] === null ? "–" : c.format(y[c.key]!)])} />}>
            <TimeChart label={c.title} years={yr} eras={rows} format={c.format} area provisional={scans} year={pick} onYear={setPick}
              series={[{ name: c.head, color: c.color, values: ys.map((y) => y[c.key]) }]} />
          </ChartCard>
        ))}
      </div>
      <p className="src">Shaded bands are Lok Sabhas. Hollow dots are years read from scans, so provisional; 2000 and the 1960s rest on part of the year’s sittings. Click a year for its sittings.</p>
      {chosen && <div className="card"><h3>Sittings read from {chosen.year}</h3><Sources key={chosen.year} ids={chosen.sitting_ids} /></div>}
    </div>
  );
}

const EXPLORE = [["/topics", "Topics", "What debates were about, split by side."], ["/words", "Words", "Compare up to five words across the years."],
  ["/gov-opposition", "Gov vs Opposition", "Which subjects each side spent its words on."], ["/leaders", "Ministers", "Who spoke the most while in office."],
  ["/mps", "MPs", "Find any MP, or compare two."], ["/coverage", "Coverage", "What has been read, and what is missing."]];

export default function Home() {
  const { data, error } = useJson<CoverageFile>("coverage.json");
  const { data: story, error: storyError } = useJson<Story>("story.json");
  if (!data || !story) return <Status error={error ?? storyError} />;
  const rows = data.lok_sabhas, loaded = rows.filter((c) => c.status !== "not_loaded");
  const sum = (f: (c: Coverage) => number | undefined) => loaded.reduce((a, c) => a + (f(c) ?? 0), 0);
  return (
    <section className="wrap">
      <div className="hero">
        <div>
          <h1 className="huge">What the Lok Sabha talks about, year by year</h1>
          <p className="lede">Debates from {loaded[0].from?.slice(0, 4)} to today, read by a machine and open to anyone. Scroll to watch the House’s attention move. Every number opens the official record.</p>
        </div>
        <div className="stats">
          <div className="stat"><b>{nf.format(sum((c) => c.processed))}</b><span>sittings read, of {nf.format(rows.reduce((a, c) => a + c.total, 0))}</span></div>
          <div className="stat"><b>{Math.round(sum((c) => c.words) / 1e6)}M</b><span>words spoken</span></div>
          <div className="stat"><b>{Math.round(sum((c) => c.speeches) / 1e3)}k</b><span>speeches</span></div>
        </div>
      </div>
      <Scrolly story={story} rows={rows} />
      <h2 className="sec">How the sittings themselves changed</h2>
      <Trends story={story} rows={rows} />
      <h2 className="sec" id="explore">Explore on your own</h2>
      <div className="grid3">
        {EXPLORE.map(([href, t, d]) => <Link key={href} href={href} className="card link"><h3>{t}</h3><p>{d}</p></Link>)}
      </div>
      <div className="card" style={{ marginTop: 20 }}><h3 style={{ marginBottom: 12 }}>What has been read so far, {dateOf(loaded.at(-1)!.sitting_ids!.at(-1)!).slice(0, 4)} back to 1952</h3><Timeline rows={rows} /></div>
    </section>
  );
}
