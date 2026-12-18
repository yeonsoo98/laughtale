import { useMemo, useState } from "react";

export type Pt = { date: string; value: number };
export type Line = { name: string; color: string; points: Pt[]; dash?: boolean };
export type Shade = { from: string; to: string; label?: string };

const W = 640, PAD = { l: 8, r: 54, t: 14, b: 26 };
const t = (d: string) => Date.parse(d);

/** 가벼운 선 그래프: 0 기준선, 회색 구간(경기침체 등), 마우스나 손가락을 대면 그날 값. 배우기, 거시경제 화면 공용 */
export function SeriesChart({ lines, fmt, height = 240, zero = false, shades = [], label }: {
  lines: Line[]; fmt: (v: number) => string; height?: number; zero?: boolean; shades?: Shade[]; label: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const g = useMemo(() => {
    const all = lines.flatMap((l) => l.points);
    if (!all.length) return null;
    const x0 = Math.min(...all.map((p) => t(p.date))), x1 = Math.max(...all.map((p) => t(p.date)));
    let y0 = Math.min(...all.map((p) => p.value)), y1 = Math.max(...all.map((p) => p.value));
    if (zero) { y0 = Math.min(y0, 0); y1 = Math.max(y1, 0); }
    const pad = (y1 - y0) * 0.08 || 1; y0 -= pad; y1 += pad;
    const X = (d: string) => PAD.l + ((t(d) - x0) / (x1 - x0 || 1)) * (W - PAD.l - PAD.r);
    const Y = (v: number) => PAD.t + (1 - (v - y0) / (y1 - y0)) * (height - PAD.t - PAD.b);
    const step = (y1 - y0) / 4, ticks = [0, 1, 2, 3, 4].map((i) => y0 + step * i);
    const years = (x1 - x0) / 3.15e10, yearStep = years > 30 ? 10 : years > 12 ? 5 : years > 5 ? 2 : 1;
    const xt: { x: number; s: string }[] = [];
    for (let y = new Date(x0).getFullYear() + 1; y <= new Date(x1).getFullYear(); y++) if (y % yearStep === 0) xt.push({ x: X(`${y}-01-01`), s: `${y}` });
    if (years < 1.5) {
      xt.length = 0;
      for (let m = new Date(x0); m.getTime() <= x1; m = new Date(m.getFullYear(), m.getMonth() + 1, 1)) {
        if (m.getTime() > x0 && m.getMonth() % 3 === 0) xt.push({ x: X(m.toISOString().slice(0, 10)), s: `${m.getFullYear() % 100}.${m.getMonth() + 1}` });
      }
    }
    return { X, Y, ticks, xt, x0, x1 };
  }, [lines, height, zero]);
  if (!g) return <p className="muted">값 없음</p>;
  const base = lines[0].points;
  const at = hover === null ? null : base[hover];
  const path = (pts: Pt[]) => pts.map((p, i) => `${i ? "L" : "M"}${g.X(p.date).toFixed(1)} ${g.Y(p.value).toFixed(1)}`).join("");
  const move = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * W;
    let best = 0, gap = Infinity;
    base.forEach((p, i) => { const d = Math.abs(g.X(p.date) - x); if (d < gap) { gap = d; best = i; } });
    setHover(best);
  };
  return (
    <figure className="sc">
      <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label} onPointerMove={move} onPointerLeave={() => setHover(null)}>
        {shades.map((s) => <rect key={s.from} x={g.X(s.from)} y={PAD.t} width={Math.max(1.5, g.X(s.to) - g.X(s.from))} height={height - PAD.t - PAD.b} fill="#e7e9ed" />)}
        {g.ticks.map((v) => <g key={v}><line x1={PAD.l} x2={W - PAD.r} y1={g.Y(v)} y2={g.Y(v)} stroke="#eef0f2" /><text x={W - PAD.r + 6} y={g.Y(v) + 4} fontSize="11" fill="#6a7380">{fmt(v)}</text></g>)}
        {zero && <line x1={PAD.l} x2={W - PAD.r} y1={g.Y(0)} y2={g.Y(0)} stroke="#9aa2ad" strokeWidth="1.2" />}
        {g.xt.map((x) => <text key={x.s} x={x.x} y={height - 8} fontSize="11" fill="#6a7380" textAnchor="middle">{x.s}</text>)}
        {lines.map((l) => <path key={l.name} d={path(l.points)} fill="none" stroke={l.color} strokeWidth="1.8" strokeDasharray={l.dash ? "5 4" : undefined} strokeLinejoin="round" />)}
        {at && <line x1={g.X(at.date)} x2={g.X(at.date)} y1={PAD.t} y2={height - PAD.b} stroke="#12161b" strokeOpacity=".35" />}
      </svg>
      <figcaption className="sc-cap">
        {lines.map((l) => {
          const p = at ? l.points.find((q) => q.date === at.date) : l.points.at(-1);
          return <span key={l.name}><i style={{ background: l.color }} />{l.name} <b>{p ? fmt(p.value) : "-"}</b></span>;
        })}
        <em>{at ? at.date : `${base.at(-1)?.date} 기준`}</em>
      </figcaption>
    </figure>
  );
}
