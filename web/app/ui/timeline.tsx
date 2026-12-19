"use client";

import { Coverage, nf, ordinal, years } from "../lib/data";

const START = 1952, END = 2027;

/** 1952 to now: one block per Lok Sabha, filled by the share of its sittings processed. */
export function Timeline({ rows }: { rows: Coverage[] }) {
  const at = (y: number) => ((y - START) / (END - START)) * 100;
  return (
    <div>
      <div className="tl" role="img" aria-label="Sittings processed, by Lok Sabha, 1952 to now">
        {rows.map((c) => {
          const a = at(c.start), b = at(c.end ?? END), done = c.total ? c.processed / c.total : 0;
          return (
            <a key={c.lok_sabha} href="/coverage" className={`${c.status}${b - a < 2 ? " thin" : ""}`} style={{ left: `${a}%`, width: `calc(${b - a}% - 2px)` }}
              title={`${ordinal(c.lok_sabha)} Lok Sabha, ${years(c)}: ${nf.format(c.processed)} of ${nf.format(c.total)} sittings processed`}>
              <i style={{ height: `${done * 100}%` }} />
              <span>{c.lok_sabha}</span>
            </a>
          );
        })}
      </div>
      <div className="tlaxis">
        {[1952, 1967, 1980, 1991, 2004, 2014, 2026].map((y) => <span key={y} style={{ left: `${at(y)}%` }}>{y}</span>)}
      </div>
      <div className="legend" style={{ marginTop: 10 }}>
        <span><i style={{ background: "var(--acc)", height: 12 }} />processed</span>
        <span><i style={{ background: "var(--band)", height: 12 }} />not processed yet</span>
      </div>
    </div>
  );
}
