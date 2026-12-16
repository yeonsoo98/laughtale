import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { wonCompact } from "../poneglyph/format";
import { LineChart } from "./PriceChart";

type Res = {
  from: string; to: string; late: boolean; months: number; paid: number; value: number; ret: number; yearly: number | null; worst: number; worst_on: string;
  assets: { key: string; name: string; group: string; weight: number; paid: number; value: number }[]; series: { date: string; paid: number; value: number }[];
};
const ASSETS: [string, string, string][] = [["yahoo:SPY", "미국 대표기업 500", "주식"], ["yahoo:QQQ", "미국 기술주 100", "주식"], ["krx:069500", "한국 대표기업 200", "주식"],
  ["yahoo:IEF", "미국 국채", "채권"], ["yahoo:GLD", "금", "금"], ["yahoo:BTC-USD", "비트코인", "코인"]];
const MIXES: { name: string; desc: string; w: Record<string, number> }[] = [
  { name: "미국 주식만", desc: "미국 대표기업 500에 전부", w: { "yahoo:SPY": 100 } },
  { name: "주식과 채권", desc: "주식 60, 채권 40", w: { "yahoo:SPY": 60, "yahoo:IEF": 40 } },
  { name: "골고루", desc: "주식 60, 채권 20, 금 15, 코인 5", w: { "yahoo:SPY": 60, "yahoo:IEF": 20, "yahoo:GLD": 15, "yahoo:BTC-USD": 5 } },
];
const yearsAgo = (n: number) => { const d = new Date(); return `${d.getFullYear() - n}-${String(d.getMonth() + 1).padStart(2, "0")}-01`; };
const STARTS: [string, string][] = [["3년 전", yearsAgo(3)], ["5년 전", yearsAgo(5)], ["10년 전", yearsAgo(10)], ["2008년 금융위기 전", "2007-10-01"]];
const AMOUNTS = [100_000, 300_000, 500_000, 1_000_000];
const COLORS = ["#0a6b4f", "#a3abb6"];
const same = (a: Record<string, number>, b: Record<string, number>) => ASSETS.every(([k]) => (a[k] ?? 0) === (b[k] ?? 0));
const ym = (d: string) => `${d.slice(0, 4)}년 ${Number(d.slice(5, 7))}월`;

/** 매달 같은 금액을 모았다면. 로그인 전후 모두 같은 화면 */
export function SavingSim({ custom = false }: { custom?: boolean }) {
  const [w, setW] = useState<Record<string, number>>(MIXES[2].w);
  const [start, setStart] = useState(STARTS[2][1]);
  const [monthly, setMonthly] = useState(500_000);
  const [r, setR] = useState<Res | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const body = JSON.stringify({ weights: w, monthly, start });
  useEffect(() => {
    if (!Object.values(w).some((x) => x > 0)) { setError("자산을 하나 이상 선택"); return; }
    let live = true;
    const t = setTimeout(() => {
      setBusy(true); setError("");
      api<Res>("/public/saving", { method: "POST", json: JSON.parse(body) }).then((x) => { if (live) setR(x); })
        .catch((e) => { if (live) setError(e.message); }).finally(() => { if (live) setBusy(false); });
    }, 300);
    return () => { live = false; clearTimeout(t); };
  }, [body]);  // eslint-disable-line react-hooks/exhaustive-deps
  const lines = useMemo(() => (r ? [
    { name: "지금 가치", color: COLORS[0], points: r.series.map((s) => ({ date: s.date, value: s.value })) },
    { name: "낸 돈", color: COLORS[1], points: r.series.map((s) => ({ date: s.date, value: s.paid })) },
  ] : []), [r]);
  const total = Object.values(w).reduce((a, b) => a + b, 0);

  return (
    <div className="sim">
      <div className="sim-opts">
        <div role="group" aria-label="무엇을 살지"><b>무엇을</b><span className="sim-mix">{MIXES.map((m) => <button key={m.name} type="button" aria-pressed={same(w, m.w)} className={same(w, m.w) ? "on" : ""} onClick={() => setW(m.w)}>{m.name}<small>{m.desc}</small></button>)}</span></div>
        <div role="group" aria-label="매달 얼마"><b>매달 얼마</b><span className="seg">{AMOUNTS.map((a) => <button key={a} type="button" className={a === monthly ? "on" : ""} onClick={() => setMonthly(a)}>{wonCompact(a)}</button>)}</span></div>
        <div role="group" aria-label="언제부터"><b>언제부터</b><span className="seg">{STARTS.map(([l, d]) => <button key={d} type="button" className={d === start ? "on" : ""} onClick={() => setStart(d)}>{l}</button>)}</span></div>
      </div>
      {custom && (
        <details className="manual sim-custom"><summary>비율 직접 정하기</summary>
          <div>{ASSETS.map(([k, n]) => (
            <label key={k} className="calc-row"><span><b>{n}</b></span><strong>{total ? Math.round(((w[k] ?? 0) / total) * 100) : 0}%</strong>
              <input type="range" min={0} max={100} step={5} value={w[k] ?? 0} aria-label={`${n} 비율`} style={{ "--p": `${w[k] ?? 0}%` } as React.CSSProperties} onChange={(e) => setW({ ...w, [k]: Number(e.target.value) })} /></label>
          ))}</div>
        </details>
      )}
      {error && <div className="error">{error}</div>}
      {!r ? !error && <div className="skel" style={{ height: 420, marginTop: 20 }} /> : (
        <div className={`sim-out${busy ? " busy" : ""}`} aria-live="polite">
          <div className="sim-head">
            <div><p>{ym(r.from)}부터 {r.months}개월, 모두 {wonCompact(r.paid)}을 냈다면</p><p className="home-total">{wonCompact(r.value)}</p>
              <p className={`home-delta ${r.ret >= 0 ? "up" : "down"}`}>{r.ret > 0 ? "+" : ""}{(r.ret * 100).toFixed(0)}%{r.yearly !== null && <span>1년에 {(r.yearly * 100).toFixed(1)}%꼴</span>}</p></div>
            <p className="sim-worst"><b className="down">{(r.worst * 100).toFixed(0)}%</b>가장 힘들었던 {ym(r.worst_on)}, 가장 좋았던 때보다 이만큼 떨어졌음. 그래도 멈추지 않고 샀을 때의 결과</p>
          </div>
          <p className="pg-legend">{lines.map((l) => <span key={l.name}><i style={{ background: l.color }} />{l.name}</span>)}</p>
          <LineChart height={280} series={lines} area />
          {r.assets.length > 1 && (
            <div className="table-wrap"><table className="stats wide">
              <thead><tr><th>자산</th><th className="num wide-only">낸 돈</th><th className="num">지금</th><th className="num">수익률</th></tr></thead>
              <tbody>{r.assets.map((a) => { const g = (a.value / a.paid - 1) * 100; return <tr key={a.key}><td>{a.name} <span className="muted">{(a.weight * 100).toFixed(0)}%</span></td><td className="num wide-only">{wonCompact(a.paid)}</td><td className="num">{wonCompact(a.value)}</td><td className={`num ${g >= 0 ? "up" : "down"}`}>{g > 0 ? "+" : ""}{g.toFixed(0)}%</td></tr>; })}</tbody>
            </table></div>
          )}
          {r.late && <p className="hint">고른 자산 중 시세가 늦게 시작하는 것이 있어 {ym(r.from)}부터 계산</p>}
          <p className="hint">실제 시세, 원화 기준. 매달 첫 거래일에 사고, 팔지 않음. 비율에서 모자란 자산을 더 사서 비율을 맞춤. 배당은 다시 투자, 세금과 수수료 제외. 과거 결과이며 앞으로의 수익을 뜻하지 않음</p>
        </div>
      )}
    </div>
  );
}
