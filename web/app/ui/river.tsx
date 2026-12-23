"use client";

import { useState } from "react";
import { Coverage, Story, pct, topicLabel, topicName, useWidth } from "../lib/data";
import { Axis, Bands, Gaps, curve, runsOf } from "./timechart";

const GREYS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)"];

/** Topics as streams: each band's thickness is its share of that year's words on a subject topic. */
export function River({ river, eras, topic, active, height, onPick }: {
  river: NonNullable<Story["river"]>; eras: Coverage[]; topic: number | null; active: number | null; height: number;
  onPick: (topic: number, year: number) => void;
}) {
  const { ref, width: W } = useWidth<HTMLDivElement>();
  const [tip, setTip] = useState<{ x: number; y: number; t: number; i: number } | null>(null);
  const T = 22, B = 26, ys = river.years, n = river.topics.length;
  const x = (y: number) => 6 + ((y - 1952) / 74) * (W - 16);
  // Largest streams in the middle, centred on the line.
  const order = river.topics.map((_, i) => i).reduce<number[]>((a, i) => (i % 2 ? [...a, i] : [i, ...a]), []);
  const total = ys.map((_, i) => river.topics.reduce((a, t) => a + t.share[i], 0));
  const scale = (height - T - B - 8) / Math.max(...total);
  const mid = T + 4 + (height - T - B - 8) / 2;
  const edge = (k: number, i: number) => mid + (order.slice(0, k).reduce((a, t) => a + river.topics[t].share[i], 0) - total[i] / 2) * scale;
  const runs = runsOf(ys, () => true);
  const yearAt = (px: number) => ys.reduce((a, y, i) => (Math.abs(x(y) - px) < Math.abs(x(ys[a]) - px) ? i : a), 0);
  const k = order.findIndex((t) => river.topics[t].topic === topic);
  const chosen = k >= 0 ? river.topics[order[k]] : null;
  const era = eras.find((e) => e.lok_sabha === active);
  const inEra = ys.map((_, i) => i).filter((i) => !era || (ys[i] >= era.start && ys[i] <= (era.end ?? 2030)));
  const best = chosen && inEra.length ? inEra.reduce((a, i) => (chosen.share[i] > chosen.share[a] ? i : a), inEra[0]) : 0;
  return (
    <div ref={ref} className="plot" style={{ height }}>
      <svg width={W} height={height} role="img" aria-label={`${n} topics as shares of words per year`}>
        <Bands eras={eras} x={x} top={0} bottom={height - B + 4} active={active} />
        <Gaps years={ys} x={x} y={mid} />
        {order.map((t, j) => runs.map((run) => {
          const a = run.map((i): [number, number] => [x(ys[i]), edge(j, i)]);
          const b = run.map((i): [number, number] => [x(ys[i]), edge(j + 1, i)]).reverse();
          const on = river.topics[t].topic === topic;
          return (
            <path key={`${t}-${run[0]}`} d={`M${curve(a)}L${curve(b)}Z`} fill={on ? "var(--acc)" : GREYS[t % 4]} stroke="var(--card)" strokeWidth={0.7}
              style={{ cursor: "pointer", transition: "fill .4s" }}
              onPointerMove={(e) => { const r = ref.current!.getBoundingClientRect(); setTip({ x: e.clientX - r.left, y: e.clientY - r.top, t, i: yearAt(e.clientX - r.left) }); }}
              onPointerLeave={() => setTip(null)}
              onClick={(e) => onPick(river.topics[t].topic, ys[yearAt(e.clientX - ref.current!.getBoundingClientRect().left)])} />
          );
        }))}
        {chosen && (
          <g pointerEvents="none">
            <circle cx={x(ys[best])} cy={(edge(k, best) + edge(k + 1, best)) / 2} r={4.5} fill="var(--ink)" stroke="var(--card)" strokeWidth={1.5} />
            <text x={Math.min(Math.max(x(ys[best]), 74), W - 84)} y={(edge(k, best) + edge(k + 1, best)) / 2 - 10} textAnchor="middle" className="strong">{topicLabel(chosen, 2)}</text>
          </g>
        )}
        <Axis x={x} y={height - 8} width={W} />
      </svg>
      {tip && (
        <div className="tip" style={{ left: Math.min(Math.max(tip.x, 80), W - 90), top: Math.max(0, tip.y - 58) }}>
          <b>{topicLabel(river.topics[tip.t])}</b><span>{topicName(river.topics[tip.t].words, 4)}</span><span>{pct(river.topics[tip.t].share[tip.i])} of topic words in {ys[tip.i]}</span>
        </div>
      )}
    </div>
  );
}
