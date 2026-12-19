"use client";

import { Coverage, ordinal, useWidth, years } from "../lib/data";

/** One measure per Lok Sabha. Lok Sabhas without data keep their place on the axis, empty. */
export function Trend({ title, note, rows, value, format, picked, onPick }: {
  title: string; note: string; rows: Coverage[]; value: (c: Coverage) => number | null | undefined;
  format: (v: number) => string; picked: boolean; onPick: (c: Coverage) => void;
}) {
  const { ref, width } = useWidth<HTMLDivElement>();
  const H = 190, B = 40, T = 22, slot = width / rows.length;
  const max = Math.max(...rows.map((c) => value(c) ?? 0), 0.0001);
  return (
    <div className="card" ref={ref} aria-current={picked}>
      <h3>{title}</h3>
      <p className="src" style={{ marginTop: 4 }}>{note}</p>
      <svg width={width} height={H} role="img" aria-label={title} style={{ display: "block", maxWidth: "100%" }}>
        <line x1={0} x2={width} y1={H - B} y2={H - B} stroke="var(--ink)" />
        {rows.map((c, i) => {
          const v = value(c), x = i * slot;
          const h = v ? (v / max) * (H - B - T) : 0;
          return (
            <g key={c.lok_sabha} onClick={() => v != null && onPick(c)} style={{ cursor: v != null ? "pointer" : "default" }}>
              <title>{v != null ? `${ordinal(c.lok_sabha)} Lok Sabha (${years(c)}): ${format(v)}${c.status === "partial" ? `, from ${c.processed} of ${c.total} sittings` : ""}. Click for the sittings.` : `${ordinal(c.lok_sabha)} Lok Sabha: not processed yet`}</title>
              <rect x={x} y={0} width={slot} height={H} fill="transparent" />
              {v != null ? (
                <>
                  <rect x={x + slot * 0.1} y={H - B - h} width={slot * 0.8} height={h} rx={2} fill="var(--acc)" opacity={c.status === "partial" ? 0.55 : 1} />
                  <text x={x + slot / 2} y={H - B - h - 5} textAnchor="middle" fontSize={slot < 22 ? 7.5 : slot < 26 ? 9 : 11} fill="var(--ink)">{format(v)}</text>
                </>
              ) : (
                <line x1={x + slot / 2 - 3} x2={x + slot / 2 + 3} y1={H - B - 6} y2={H - B - 6} stroke="var(--s4)" />
              )}
              <text x={x + slot / 2} y={H - B + 15} textAnchor="middle" fontSize={11} fill={v != null ? "var(--ink)" : "var(--s4)"}>{c.lok_sabha}</text>
              {(slot > 34 || c.lok_sabha % 5 === 3) && <text x={i === rows.length - 1 ? width : x + slot / 2} y={H - B + 30} textAnchor={i === rows.length - 1 ? "end" : "middle"} fontSize={10} fill="var(--mute)">{c.start}</text>}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
