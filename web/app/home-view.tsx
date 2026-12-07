"use client";

import Link from "next/link";
import { Finding, HomeFile, nf, pct, useJson } from "./lib/data";

function sentence(f: Finding): { title: string; body: string; link: string } {
  const v = f.values;
  if (f.kind === "gov_share") {
    return {
      title: `Government benches spoke ${pct(v.ls16 as number)} of party words in the median 2010s sitting, against ${pct(v.ls3 as number)} in the 1960s`,
      body: "Share of words spoken by MPs of the ruling side, per sitting, with the side set by each sitting’s date. The 1960s figure is provisional OCR.",
      link: "Government vs opposition",
    };
  }
  if (f.kind === "topic_gap") {
    const g = v.gap_points as number;
    return {
      title: `The widest topic gap: “${(v.words as string[]).join(", ")}”, ${Math.abs(g).toFixed(1)} points more of the ${g > 0 ? "opposition’s" : "government’s"} words`,
      body: "Compares how much of each side’s own words went to a topic, in the 16th Lok Sabha sample.",
      link: "Topics",
    };
  }
  return {
    title: `${v.name as string} spoke the most words of any minister in the ${(v.lok_sabha as number) === 3 ? "3rd" : "16th"} Lok Sabha sample: ${nf.format(v.words as number)}`,
    body: `${v.pm ? "Prime Minister. " : ""}Counts every speech by people seen answering as ministers.`,
    link: "Leaders",
  };
}

export default function HomeView() {
  const { data, error } = useJson<HomeFile>("/data/pilot/home.json");
  if (error) return <section className="wrap"><p>{error}</p></section>;
  if (!data) return <section className="wrap"><p className="lede">Loading pilot data…</p></section>;
  return (
    <section className="wrap stack">
      <div>
        <h1>What changed in the Lok Sabha between the 1960s and the 2010s</h1>
        <p className="lede">
          Four measured findings from a pilot sample of sittings. Each one opens the page it comes from, and every
          figure there links to the sittings it was counted from.
        </p>
      </div>
      <div className="grid2">
        {data.findings.map((f, i) => {
          const s = sentence(f);
          const n = (f.sitting_ids ?? f.speech_ids ?? []).length;
          return (
            <Link key={i} href={f.href} className="card" style={{ textDecoration: "none", color: "inherit" }}>
              <div className="src" style={{ marginTop: 0 }}>Finding {i + 1}</div>
              <h2 style={{ marginTop: 6 }}>{s.title}</h2>
              <p className="src">{s.body} Built from {nf.format(n)} {f.sitting_ids ? "sittings" : "speeches"}.</p>
              <span style={{ color: "var(--acc)", fontWeight: 500 }}>{s.link} →</span>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
