"use client";

import { CoverageFile, nf, ordinal, pct, useJson, years } from "../lib/data";
import { Status } from "../ui/common";
import { Timeline } from "../ui/timeline";

export default function CoveragePage() {
  const { data, error } = useJson<CoverageFile>("coverage.json");
  if (!data) return <Status error={error} />;
  const rows = data.lok_sabhas, done = rows.reduce((a, c) => a + c.processed, 0), total = rows.reduce((a, c) => a + c.total, 0);
  return (
    <section className="wrap stack">
      <div>
        <h1>{nf.format(done)} of {nf.format(total)} sittings processed</h1>
        <p className="lede">Last updated {new Date(data.updated).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}. This page refreshes as more sittings are read.</p>
      </div>
      <div className="card"><Timeline rows={rows} /></div>
      <div className="card scroll">
        <table>
          <thead><tr><th>Lok Sabha</th><th>Years</th><th>Sittings</th><th>Dates read</th><th>Text</th><th>Speeches linked to an MP</th><th>Government/opposition</th><th>Hindi edition</th></tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.lok_sabha} className={c.status}>
                <td>{ordinal(c.lok_sabha)}</td><td>{years(c)}</td>
                <td>{nf.format(c.processed)} / {nf.format(c.total)}</td>
                <td>{c.from ? `${c.from} to ${c.to}` : "–"}</td>
                <td>{c.text ? (c.provisional ? `${c.text}, provisional` : c.text) : "–"}</td>
                <td>{c.linked === undefined ? "–" : c.linked_ready ? pct(c.linked) : "not yet linked"}</td>
                <td>{c.sides_ready ? (c.needs_review ? `yes, ${c.needs_review} dates to check` : "yes") : c.status === "not_loaded" ? "–" : "not yet"}</td>
                <td>{nf.format(c.hindi_processed)} / {nf.format(c.hindi_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="src">All numbers come from the main edition. From 2009 it prints each speech in the language it was spoken in; in the 1999–2009 volumes many Hindi speeches appear in English translation. The Hindi edition prints the same debates again, so it is listed here but not counted twice.</p>
    </section>
  );
}
