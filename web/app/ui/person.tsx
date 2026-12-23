"use client";

import { ReactNode, useState } from "react";
import { MpProfile, dateOf, nf, nice, partyName, sittingOfSpeech, topicLabel, useJson } from "../lib/data";
import { Sources } from "./common";

/** Ruled index card: name, role, most distinctive words, totals. */
export function IndexCard({ mp, role, other, children }: { mp: MpProfile; role: ReactNode; other?: MpProfile | null; children?: ReactNode }) {
  const stat = (label: string, a: number, b?: number) => (
    <div className="stat"><b>{nf.format(a)}</b><span>{label}{b !== undefined ? ` · vs ${nf.format(b)}` : ""}</span></div>
  );
  return (
    <div className="index">
      <h2>{mp.name}</h2>
      <div className="role">{role}</div>
      {mp.signature.length > 0 && (
        <>
          <div className="src">Signature words</div>
          <div className="sig">{mp.signature.slice(0, 5).map((s) => <span key={s.w} title={`Score ${s.z}, said ${s.n} times`}>{nice(s.w)}</span>)}</div>
        </>
      )}
      <div className="kpis">
        {stat("words", mp.words, other?.words)}{stat("speeches", mp.speeches, other?.speeches)}{stat("sittings spoken in", mp.sittings, other?.sittings)}
      </div>
      {children}
    </div>
  );
}

export function PersonTopics({ mp }: { mp: MpProfile }) {
  const [pick, setPick] = useState(0);
  if (!mp.topics.length) return <p className="src">No English speeches long enough to sort into topics.</p>;
  const max = mp.topics[0].n, t = mp.topics[pick] ?? mp.topics[0];
  return (
    <>
      <div className="bars" style={{ marginTop: 10 }}>
        {mp.topics.map((x, i) => (
          <button key={x.words.join()} className={`row bar${i ? "" : " top"}`} aria-pressed={i === pick} onClick={() => setPick(i)}>
            <span>{topicLabel(x)}</span><span className="t"><i style={{ width: `${(x.n / max) * 100}%` }} /></span><span className="v">{nf.format(x.n)}</span>
          </button>
        ))}
      </div>
      <p className="src">Words in English speeches of 50 words or more. Sittings for “{topicLabel(t)}”{t.ai_named ? " (AI-named)" : ""}:</p>
      <Sources key={`${mp.key}${pick}`} cited={t.speeches_by_sitting} />
    </>
  );
}

export function Signature({ mp }: { mp: MpProfile }) {
  const max = mp.signature[0]?.z ?? 1;
  return (
    <div className="bars" style={{ marginTop: 10 }}>
      {mp.signature.map((s, i) => (
        <div key={s.w} className={`bar${i ? "" : " top"}`}><span>{nice(s.w)}</span><span className="t"><i style={{ width: `${(s.z / max) * 100}%` }} /></span><span className="v">{nf.format(s.n)}×</span></div>
      ))}
      <p className="src">How far each word sets them apart from everyone else in the same Lok Sabha (weighted log-odds, English speeches), with how often they said it.</p>
    </div>
  );
}

export function Longest({ mp, ls, n = 6 }: { mp: MpProfile; ls: number; n?: number }) {
  const { data } = useJson<Record<string, { url: string }>>(`ls${ls}/sittings.json`);
  return mp.longest.slice(0, n).map((s) => {
    const sit = sittingOfSpeech(s.id);
    return (
      <div key={s.id} className="speech">
        <time>{dateOf(sit)}</time>
        <div>{s.title ?? `Speech ${Number(s.id.slice(-4))} of the sitting`}<small>{nf.format(s.words)} words</small></div>
        <a href={data?.[sit]?.url} target="_blank" rel="noreferrer">Open record ↗</a>
      </div>
    );
  });
}

export const roleOf = (mp: MpProfile) => `${partyName(mp.party)}${mp.constituency ? ` · ${mp.constituency}${mp.state ? `, ${mp.state.replace(/\b\w/g, (c) => c.toUpperCase())}` : ""}` : mp.key.startsWith("RS") ? " · minister from the Rajya Sabha" : ""}`;
