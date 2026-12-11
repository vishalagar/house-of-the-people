"use client";

import Link from "next/link";
import { useState } from "react";
import { Coverage, CoverageFile, nf, ordinal, pct, useJson, years } from "./lib/data";
import { Sources, Status } from "./ui/common";
import { Timeline } from "./ui/timeline";
import { Trend } from "./ui/trend";

const short = (v: number) => (v >= 1000 ? `${Math.round(v / 1000)}k` : String(Math.round(v)));

const TRENDS: { title: string; note: string; value: (c: Coverage) => number | null | undefined; format: (v: number) => string }[] = [
  { title: "Government share of party words", note: "Median sitting. Independents and the chair are left out.", value: (c) => c.government_share, format: (v) => pct(v, 0) },
  { title: "Speeches per sitting", note: "Median sitting. Every turn by an MP or minister counts, however short.", value: (c) => c.speeches_per_sitting, format: short },
  { title: "Words spoken per sitting", note: "Median sitting, MPs and ministers.", value: (c) => c.words_per_sitting, format: short },
  { title: "Written answers in the record", note: "Share of the printed text. Some editions print them in separate volumes.", value: (c) => c.written_share, format: (v) => pct(v, 0) },
];

export default function Home() {
  const { data, error } = useJson<CoverageFile>("coverage.json");
  const [pick, setPick] = useState<{ t: number; ls: number } | null>(null);
  if (!data) return <Status error={error} />;
  const rows = data.lok_sabhas;
  const loaded = rows.filter((c) => c.status !== "not_loaded");
  const words = loaded.reduce((a, c) => a + (c.words ?? 0), 0);
  const chosen = pick && rows.find((c) => c.lok_sabha === pick.ls);
  return (
    <section className="wrap stack">
      <div>
        <h1>How Lok Sabha debates changed, from 1952 to now</h1>
        <p className="lede">
          {nf.format(loaded.reduce((a, c) => a + c.processed, 0))} sittings and {nf.format(Math.round(words / 1e5) / 10)} million
          words read so far. Every number links to the official record it was counted from.
        </p>
      </div>
      <div className="card"><h3 style={{ marginBottom: 12 }}>What is included so far</h3><Timeline rows={rows} /></div>
      <div className="grid2">
        {TRENDS.map((t, i) => (
          <Trend key={t.title} {...t} rows={rows} picked={pick?.t === i} onPick={(c) => setPick({ t: i, ls: c.lok_sabha })} />
        ))}
      </div>
      <p className="src">Numbers under each bar are Lok Sabhas. Lighter bars cover part of a Lok Sabha; a dash means not processed yet. Lok Sabhas before 2009 are read from scans and are provisional. Click a bar for its sittings.</p>
      {chosen && pick && (
        <div className="card">
          <h3>{TRENDS[pick.t].title}: {ordinal(chosen.lok_sabha)} Lok Sabha, {years(chosen)}</h3>
          <Sources key={chosen.lok_sabha} ids={chosen.sitting_ids} />
        </div>
      )}
      <div className="grid3">
        {[["/words", "Words", "Follow a word across the years"], ["/mps", "MPs", "Find an MP and what they spoke on"],
          ["/gov-opposition", "Government and opposition", "Who spoke how much, and in which words"],
          ["/leaders", "Ministers", "Who spoke the most"], ["/topics", "Topics", "What debates were about"],
          ["/coverage", "Coverage", "What is processed and what is missing"]].map(([href, t, d]) => (
          <Link key={href} href={href} className="card link"><h3>{t} →</h3><p className="src" style={{ marginTop: 4 }}>{d}</p></Link>
        ))}
      </div>
    </section>
  );
}
