"use client";

import { ReactNode, useState } from "react";
import { Coverage, ordinal, useWidth } from "../lib/data";

export type Series = { name: string; color: string; values: (number | null)[] };
const FIRST = 1952, LAST = 2026;

/** Runs of consecutive years with a value; anything between runs is a gap and is drawn as one. */
export function runsOf(years: number[], has: (i: number) => boolean): number[][] {
  const out: number[][] = [];
  years.forEach((y, i) => {
    if (!has(i)) return;
    const run = out[out.length - 1];
    if (run && years[run[run.length - 1]] === y - 1) run.push(i);
    else out.push([i]);
  });
  return out;
}

/** Soft curve through points that never overshoots them. */
export const curve = (pts: [number, number][]) =>
  pts.map(([x, y], i) => {
    if (!i) return `${x},${y}`;
    const [px, py] = pts[i - 1], m = (px + x) / 2;
    return `C${m},${py} ${m},${y} ${x},${y}`;
  }).join("");

export function Bands({ eras, x, top, bottom, active }: { eras: Coverage[]; x: (y: number) => number; top: number; bottom: number; active?: number | null }) {
  return (
    <g>
      {eras.map((e, i) => (
        <rect key={e.lok_sabha} x={x(e.start)} width={Math.max(0, x(e.end ?? LAST + 0.5) - x(e.start))} y={top} height={bottom - top}
          className={e.lok_sabha === active ? "band on" : i % 2 ? "band" : "band odd"} />
      ))}
    </g>
  );
}

/** "not yet read" between the years that are processed. */
export function Gaps({ years, x, y, first = FIRST }: { years: number[]; x: (y: number) => number; y: number; first?: number }) {
  const edges: [number, number][] = [];
  let last = first;
  years.forEach((v) => { if (v - last > 1) edges.push([last, v]); last = v; });
  return <>{edges.map(([a, b]) => x(b) - x(a) > 84 && <text key={a} x={(x(a) + x(b)) / 2} y={y} textAnchor="middle" className="gaptext">not yet read</text>)}</>;
}

export function Axis({ x, y, width, from = FIRST }: { x: (y: number) => number; y: number; width: number; from?: number }) {
  const step = width < 520 ? 20 : 10, first = Math.ceil(from / step) * step;
  return <>{Array.from({ length: Math.floor((LAST - first) / step) + 1 }, (_, i) => first + i * step).map((v) => <text key={v} x={x(v)} y={y} textAnchor="middle">{v}</text>)}</>;
}

export function DataTable({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <div className="scroll tall">
      <table><thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.map((r) => <tr key={String(r[0])}>{r.map((v, i) => <td key={i}>{v}</td>)}</tr>)}</tbody></table>
    </div>
  );
}

export function ChartCard({ title, children, table, note, big }: { title: string; children: ReactNode; table: ReactNode; note?: ReactNode; big?: boolean }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <div className="card">
      <div className="cardhead">
        {big ? <h2>{title}</h2> : <h3>{title}</h3>}
        <button className="btn small" aria-pressed={asTable} onClick={() => setAsTable(!asTable)}>{asTable ? "View as chart" : "View as table"}</button>
      </div>
      {asTable ? table : children}
      {note && <p className="src">{note}</p>}
    </div>
  );
}

/** Lines on one time axis: bands per Lok Sabha, gaps, the peak marked, values on hover. */
export function TimeChart({ years, series, eras, format, height = 250, onYear, year, provisional, area, label }: {
  years: number[]; series: Series[]; eras: Coverage[]; format: (v: number) => string; height?: number;
  onYear?: (y: number) => void; year?: number | null; provisional?: boolean[]; area?: boolean; label: string;
}) {
  const { ref, width: W } = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const named = series.length > 1 && W > 560;
  const L = 10, R = named ? 112 : 14, T = 24, B = 26;
  const x = (y: number) => L + ((y - FIRST) / (LAST - FIRST)) * (W - L - R);
  const max = Math.max(1e-9, ...series.flatMap((s) => s.values.map((v) => v ?? 0))) * 1.12;
  const y = (v: number) => height - B - (v / max) * (height - B - T);
  const near = (px: number) => {
    const at = FIRST + ((px - L) / (W - L - R)) * (LAST - FIRST);
    const best = years.reduce((a, _, i) => (Math.abs(years[i] - at) < Math.abs(years[a] - at) ? i : a), 0);
    return Math.abs(years[best] - at) < 3 ? best : null;
  };
  const top = series[0]?.values.reduce<number>((a, v, i) => ((v ?? -1) > (series[0].values[a] ?? -1) ? i : a), 0) ?? 0;
  const ends = series.map((s) => ({ ...s, at: y(s.values.filter((v): v is number => v !== null).at(-1) ?? 0) + 4 })).sort((a, b) => a.at - b.at);
  ends.forEach((e, i) => { if (i && e.at < ends[i - 1].at + 16) ends[i] = { ...e, at: ends[i - 1].at + 16 }; });
  const over = Math.max(0, (ends.at(-1)?.at ?? 0) - (height - B));
  const peak = series[0]?.values[top];
  return (
    <div ref={ref} className="plot">
      <svg width={W} height={height} role="img" aria-label={label} style={{ cursor: onYear && hover !== null ? "pointer" : "default" }}
        onPointerMove={(e) => setHover(near(e.clientX - e.currentTarget.getBoundingClientRect().left))} onPointerLeave={() => setHover(null)}
        onClick={(e) => { const i = near(e.clientX - e.currentTarget.getBoundingClientRect().left); if (i !== null) onYear?.(years[i]); }}>
        <Bands eras={eras} x={x} top={T - 10} bottom={height - B} active={null} />
        <Gaps years={years} x={x} y={(height - B + T) / 2} />
        <line x1={L} x2={W - R} y1={height - B} y2={height - B} stroke="var(--ink)" />
        <Axis x={x} y={height - 8} width={W} />
        {year && <line x1={x(year)} x2={x(year)} y1={T - 10} y2={height - B} stroke="var(--acc)" />}
        {hover !== null && <line x1={x(years[hover])} x2={x(years[hover])} y1={T - 10} y2={height - B} stroke="var(--s4)" />}
        {series.map((s) => runsOf(years, (i) => s.values[i] !== null).map((run) => {
          const pts = run.map((i): [number, number] => [x(years[i]), y(s.values[i]!)]);
          return (
            <g key={s.name + run[0]}>
              {area && <path d={`M${curve(pts)}L${pts.at(-1)![0]},${height - B}L${pts[0][0]},${height - B}Z`} fill={s.color} opacity={0.16} />}
              <path d={`M${curve(pts)}`} fill="none" stroke={s.color} strokeWidth={2.5} />
              {run.length === 1 && <circle cx={pts[0][0]} cy={pts[0][1]} r={3.5} fill={s.color} />}
            </g>
          );
        }))}
        {provisional && series.map((s) => years.map((yr, i) => provisional[i] && s.values[i] !== null && (
          <circle key={s.name + yr} cx={x(yr)} cy={y(s.values[i]!)} r={2.6} fill="var(--card)" stroke={s.color} strokeWidth={1.4} />
        )))}
        {hover !== null && series.map((s) => s.values[hover] !== null && <circle key={s.name} cx={x(years[hover])} cy={y(s.values[hover]!)} r={4.5} fill={s.color} />)}
        {peak != null && (
          <g>
            <circle cx={x(years[top])} cy={y(peak)} r={5} fill="var(--acc)" />
            <text x={Math.min(Math.max(x(years[top]), 62), W - R - 50)} y={y(peak) - 10} textAnchor="middle" className="strong">{format(peak)} in {years[top]}</text>
          </g>
        )}
        {named && ends.map((e) => <text key={e.name} x={W - R + 8} y={e.at - over} className="strong" style={{ fill: e.color }}>{e.name}</text>)}
      </svg>
      {hover !== null && (
        <div className="tip" style={{ left: Math.min(Math.max(x(years[hover]), 70), W - 80) }}>
          <b>{years[hover]}</b>
          {series.map((s) => <span key={s.name}>{series.length > 1 ? `${s.name}: ` : ""}{s.values[hover] === null ? "too little text" : format(s.values[hover]!)}</span>)}
        </div>
      )}
    </div>
  );
}

export const eraName = (c: Coverage) => `${ordinal(c.lok_sabha)} Lok Sabha`;
