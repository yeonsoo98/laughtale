import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { usePersistentState } from "../lib/persist";
import { wonCompact, usdCompact } from "../poneglyph/format";
import { eps, price, sp, tone, xx } from "../lib/num";

/* 관심 종목 '계산' 을 누르면 펼쳐지는 분석 패널.
   1 적정주가 범위 (비관, 기준, 낙관)  2 배수 근거 (과거 범위, 비교, 성장 또는 EV 구성)  3 계산 풀이  4 내 판단 기록
   배수를 바꾸면 적정주가를 바로 다시 계산 (서버는 재료만 줌) */

type Band = { points: [string, number][]; n: number; low?: number; mid?: number; high?: number; min?: number; max?: number; from?: string | null; skipped?: number };
type Sc = { bear: number | null; base: number | null; bull: number | null; from: string };
type PeerStat = { median: number | null; median_others: number | null; n: number; basis: string };
type Peer = { key: string; name: string; sector: string; per: number | null; ev: number | null; me: boolean; in_set: boolean };
type Quarter = { quarter: string; actual: number; surprise: number | null; method: string };
type Note = {
  id: number; date: string; method: string; method_ko: string; multiple: number; metric: number | null; metric_label: string;
  price_at: number; fair: number; memo: string; now: number | null; ret: number | null; gap: number | null; reached: string | null; view: string;
};
type A = {
  key: string; name: string; currency: string; price: number; price_date: string; sector: string; industry: string; group: string; yahoo: string; fetched_at: string;
  per: { current: number | null; eps_ttm: number | null; eps: Record<string, number | null>; analysts: Record<string, number | null>; quarters: Quarter[]; method: string[];
    issue: string; band: Band; peg: { growth: number | null; peg: number | null; per_at_1: number | null; issue: string }; peers: PeerStat; scenarios: Sc };
  ev: { issue: string; market_cap?: number; debt?: number | null; cash?: number | null; net_debt?: number; ev?: number; ebitda?: number; multiple?: number; shares?: number;
    ebitda_q: [string, number][]; debt_at?: string; band: Band; peers: PeerStat; scenarios: Sc };
  peers: Peer[]; notes: Note[];
};
type Method = "per" | "ev";
const KEYS = ["bear", "base", "bull"] as const;
const SC_KO = { bear: "비관", base: "기준", bull: "낙관" };
const BASIS_KO: Record<string, string> = { "+1y": "내년 예상 EPS", "0y": "올해 예상 EPS", ttm: "최근 4분기 EPS" };

export function Analysis({ itemId, basis, onSaved }: { itemId: number; basis: string; onSaved: () => void }) {
  const [a, setA] = useState<A | null>(null);
  const [error, setError] = useState("");
  const [method, setMethod] = usePersistentState<Method>("analysis.method", "per");
  const [sc, setSc] = useState<Record<Method, Record<string, string>>>({ per: {}, ev: {} });
  const [dirty, setDirty] = useState(false);
  const [msg, setMsg] = useState("");

  const load = () => api<A>(`/watch/items/${itemId}/analysis`).then((r) => {
    setA(r);
    const s = (x: Sc) => Object.fromEntries(KEYS.map((k) => [k, x[k] != null ? String(x[k]) : ""]));
    setSc({ per: s(r.per.scenarios), ev: s(r.ev.scenarios) });
    setDirty(false);
  }).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [itemId]);  // eslint-disable-line react-hooks/exhaustive-deps

  // 고른 방식을 못 쓰면 다른 방식으로 (적자라 PER 이 없으면 EV/EBITDA, ADR 처럼 EV 가 없으면 PER)
  const m: Method = !a ? method : method === "ev" && a.ev.multiple == null && a.per.current != null ? "per"
    : method === "per" && a.per.current == null && a.ev.multiple != null ? "ev" : method;
  const ccy = a?.currency ?? "USD";
  const epsUsed = a ? a.per.eps[basis] ?? a.per.eps["0y"] ?? a.per.eps_ttm : null;
  const fairOf = (mult: number | null): number | null => {
    if (!a || mult == null || !Number.isFinite(mult)) return null;
    if (m === "per") return epsUsed != null && epsUsed > 0 ? mult * epsUsed : null;
    const e = a.ev;
    return e.ebitda && e.shares ? (mult * e.ebitda - (e.net_debt ?? 0)) / e.shares : null;
  };
  const mults = useMemo(() => Object.fromEntries(KEYS.map((k) => [k, sc[m][k] ? Number(sc[m][k]) : null])) as Record<string, number | null>, [sc, m]);
  const setMult = (k: string, v: number | string) => { setSc({ ...sc, [m]: { ...sc[m], [k]: String(typeof v === "number" ? +v.toFixed(1) : v) } }); setDirty(true); setMsg(""); };
  const setAll = (b: Band) => { if (b.low == null) return; setSc({ ...sc, [m]: { bear: (+b.low).toFixed(1), base: (+b.mid!).toFixed(1), bull: (+b.high!).toFixed(1) } }); setDirty(true); };

  const save = async () => {
    await api(`/watch/items/${itemId}/scenarios`, { method: "PUT", json: { method: m, bear: mults.bear, base: mults.base, bull: mults.bull } });
    setDirty(false); setMsg("저장함"); onSaved();
  };
  const reset = async () => {
    await api(`/watch/items/${itemId}/scenarios`, { method: "PUT", json: { method: m } });
    setMsg("과거 범위로 되돌림"); load(); onSaved();
  };

  if (error) return <div className="an"><p className="error">{error}</p></div>;
  if (!a) return <div className="an"><p className="muted">과거 EPS, 재무, 10년 주가를 받는 중 (처음 한 번만 몇 초)</p></div>;

  const cur = m === "per" ? a.per.current : a.ev.multiple ?? null;
  const band = m === "per" ? a.per.band : a.ev.band;
  const ps = m === "per" ? a.per.peers : a.ev.peers;
  const unit = m === "per" ? "PER" : "EV/EBITDA";
  const issue = m === "per" ? a.per.issue : a.ev.issue;
  const fair = { bear: fairOf(mults.bear), base: fairOf(mults.base), bull: fairOf(mults.bull) };

  return (
    <div className="an">
      <div className="an-head">
        <div className="seg">
          <button className={m === "per" ? "on" : ""} onClick={() => setMethod("per")} disabled={a.per.current == null} title={a.per.issue || ""}>PER 방식</button>
          <button className={m === "ev" ? "on" : ""} onClick={() => setMethod("ev")} disabled={a.ev.multiple == null} title={a.ev.issue || ""}>EV/EBITDA 방식</button>
        </div>
        <span className="muted">
          현재가 <b className="ink">{price(a.price, ccy)}</b> ({a.price_date.slice(5)}) / 지금 {unit} <b className="ink">{xx(cur)}</b>
          {m === "per" ? ` / 곱하는 값 ${BASIS_KO[basis]} ${eps(epsUsed, ccy)}` : a.ev.ebitda ? ` / 곱하는 값 최근 4분기 EBITDA ${big(a.ev.ebitda, ccy)}` : ""}
          {a.sector && ` / 업종 ${a.sector}`}
        </span>
      </div>
      {method === "ev" && m === "per" && <p className="an-issue">EV/EBITDA 를 쓸 수 없어 PER 로 표시: {a.ev.issue}</p>}
      {method === "per" && m === "ev" && <p className="an-issue">PER 을 쓸 수 없어 EV/EBITDA 로 표시: {a.per.issue}</p>}
      {issue && <p className="an-issue">{issue}</p>}

      {/* 1. 적정주가 범위 */}
      <section className="an-sec">
        <h4>적정주가 범위 <span className="muted">배수를 바꾸면 바로 다시 계산</span></h4>
        <RangeBar price={a.price} fair={fair} ccy={ccy} />
        <div className="an-sc">
          {KEYS.map((k) => (
            <div key={k} className={`sc sc-${k}`}>
              <div className="sc-top"><span>{SC_KO[k]}</span>
                <label><input type="number" step="0.5" min={0} value={sc[m][k] ?? ""} onChange={(e) => setMult(k, e.target.value)} />배</label>
              </div>
              <b>{price(fair[k], ccy)}</b>
              <span className={tone(fair[k] != null ? fair[k]! - a.price : null)}>{fair[k] != null ? `현재가 대비 ${sp((fair[k]! / a.price - 1) * 100, 1)}` : "-"}</span>
            </div>
          ))}
        </div>
        <div className="an-actions">
          <button className={dirty ? "" : "ghost"} onClick={save} disabled={!dirty || mults.base == null}>시나리오 저장</button>
          <button className="link" onClick={reset}>과거 범위로 되돌리기</button>
          <span className="muted">{(m === "per" ? a.per.scenarios.from : a.ev.scenarios.from) === "saved" ? "저장한 배수" : band.n >= 3 ? "처음 값 = 과거 범위 (하단, 중앙, 상단)" : "처음 값 = 지금 배수 x 0.8, 1, 1.2"}</span>
          {msg && <span className="ok">{msg}</span>}
          {m === "per" && <span className="muted">{a.per.scenarios.from === "saved" ? "표의 적정주가도 저장한 기준 배수로 계산" : "표의 적정주가는 지금 PER 로 계산한 값이라 여기와 다름. 저장하면 표도 이 기준 배수로 계산"}</span>}
        </div>
      </section>

      {/* 2. 배수 근거 */}
      <section className="an-sec">
        <h4>배수 근거 <span className="muted">숫자를 누르면 그 값이 기준 배수로</span></h4>
        <div className="an-grid">
          <div className="an-card">
            <div className="an-card-h"><b>과거 범위</b><span className="muted">{band.n ? (m === "per" ? `${band.from?.slice(0, 4)}년부터 월별 ${band.n}개` : `연말 기준 ${band.n}개`) : ""}</span></div>
            {band.n >= 2 ? <BandChart band={band} cur={cur} bars={m === "ev"} /> : <p className="muted">과거 자료 부족</p>}
            {band.low != null && (
              <div className="chips">
                <Chip label="하단" v={band.low} onPick={(v) => setMult("bear", v)} />
                <Chip label="중앙" v={band.mid!} onPick={(v) => setMult("base", v)} strong />
                <Chip label="상단" v={band.high!} onPick={(v) => setMult("bull", v)} />
                <button className="link" onClick={() => setAll(band)}>셋 다 넣기</button>
              </div>
            )}
            <p className="an-note">{m === "per"
              ? `그 시점 최근 4분기 조정 EPS 기준 (지금 PER 과 같은 기준). 하단, 상단 = 하위, 상위 20%${band.skipped ? `, 적자이거나 EPS 가 너무 작은 ${band.skipped}개월 제외` : ""}`
              : "연말 종가 x 주식 수 + 부채 - 현금, 그해 EBITDA 로 나눔"}</p>
          </div>

          <div className="an-card">
            <div className="an-card-h"><b>비교</b><span className="muted">{ps.basis} {ps.n}개</span></div>
            <DotStrip peers={a.peers.filter((p) => p.in_set)} field={m === "per" ? "per" : "ev"} median={ps.median_others} />
            <div className="chips">
              {ps.median_others != null && <Chip label="다른 종목 중앙값" v={ps.median_others} onPick={(v) => setMult("base", v)} strong />}
              {cur != null && <Chip label="지금" v={cur} onPick={(v) => setMult("base", v)} />}
            </div>
            <p className="an-note">{cur != null && ps.median_others ? `지금 ${unit} 이 비교 대상 중앙값보다 ${sp((cur / ps.median_others - 1) * 100, 0)}` : "비교 대상이 적음"}. 대상: 내 관심 종목 중 {ps.basis.startsWith("같은 업종") ? "Yahoo 업종이 같은 종목" : "같은 묶음"}</p>
          </div>

          {m === "per" ? (
            <div className="an-card">
              <div className="an-card-h"><b>성장 반영 (PEG)</b><span className="muted">PER ÷ EPS 성장률</span></div>
              <PegGauge peg={a.per.peg.peg} />
              <table className="mini">
                <tbody>
                  <tr><th>내년 EPS 성장률 (애널리스트)</th><td className={tone(a.per.peg.growth)}>{a.per.peg.growth != null ? sp(a.per.peg.growth * 100, 1) : "-"}</td></tr>
                  <tr><th>PEG</th><td>{a.per.peg.peg != null ? a.per.peg.peg.toFixed(2) : "-"}</td></tr>
                </tbody>
              </table>
              <div className="chips">{a.per.peg.per_at_1 != null && <Chip label="PEG 1 이 되는 PER" v={a.per.peg.per_at_1} onPick={(v) => setMult("base", v)} strong />}</div>
              <p className="an-note">{a.per.peg.issue || "PEG 1 = 성장률만큼의 PER (피터 린치 기준). 1 아래면 성장에 비해 싸고, 2 위면 비싼 편"}</p>
            </div>
          ) : (
            <div className="an-card">
              <div className="an-card-h"><b>EV 구성</b><span className="muted">회사 전체를 사는 값</span></div>
              <EvStack ev={a.ev} ccy={ccy} />
              <p className="an-note">빚은 사는 사람이 떠안고 현금은 가져가므로 시가총액에 더하고 뺌. 최근 분기 ({a.ev.debt_at}) 재무상태표 기준</p>
            </div>
          )}
        </div>
      </section>

      {/* 3. 계산 풀이 */}
      <details className="an-sec an-steps" open>
        <summary><h4>계산 풀이</h4></summary>
        {m === "per" ? <PerSteps a={a} basis={basis} epsUsed={epsUsed} base={mults.base} fair={fair.base} /> : <EvSteps a={a} base={mults.base} fair={fair.base} />}
        <p className="an-note">출처 Yahoo Finance ({a.yahoo}) Analysis, 재무제표. {a.fetched_at?.slice(0, 10)} 받음. 대략값: 배수와 예상치를 그대로 믿는 계산</p>
      </details>

      {/* 4. 판단 기록 */}
      <NoteBox a={a} itemId={itemId} method={m} mult={mults.base} fair={fair.base} sc={mults}
        metric={m === "per" ? epsUsed : a.ev.ebitda ?? null} metricLabel={m === "per" ? BASIS_KO[basis] : "최근 4분기 EBITDA"} onChange={load} />
    </div>
  );
}

const big = (v: number | null | undefined, ccy: string) => (v == null ? "-" : ccy === "KRW" ? wonCompact(v) : usdCompact(v));

function Chip({ label, v, onPick, strong }: { label: string; v: number; onPick: (v: number) => void; strong?: boolean }) {
  return <button className={`chip-btn${strong ? " strong" : ""}`} onClick={() => onPick(v)} title="기준 배수로 넣기">{label} <b>{v.toFixed(1)}</b></button>;
}

/** 적정주가 범위: 비관~낙관 띠, 기준 표시, 현재가 표시 */
function RangeBar({ price: p, fair, ccy }: { price: number; fair: Record<string, number | null>; ccy: string }) {
  const vals = [p, fair.bear, fair.base, fair.bull].filter((v): v is number => v != null && v > 0);
  if (vals.length < 2) return <p className="muted">배수를 넣으면 범위가 보임</p>;
  const lo = Math.min(...vals) * 0.9, hi = Math.max(...vals) * 1.08;
  const W = 760, x = (v: number) => 20 + ((v - lo) / (hi - lo)) * (W - 40);
  const b0 = fair.bear ?? fair.base, b1 = fair.bull ?? fair.base;
  return (
    <svg viewBox={`0 0 ${W} 86`} className="rangebar" role="img" aria-label="적정주가 범위">
      <line x1={20} x2={W - 20} y1={44} y2={44} className="rb-axis" />
      {b0 != null && b1 != null && <rect x={x(Math.min(b0, b1))} y={34} width={Math.max(2, Math.abs(x(b1) - x(b0)))} height={20} rx={4} className="rb-band" />}
      {(["bear", "bull"] as const).map((k) => fair[k] != null && (
        <g key={k}>
          <line x1={x(fair[k]!)} x2={x(fair[k]!)} y1={34} y2={54} className="rb-edge" />
          <text x={x(fair[k]!)} y={72} textAnchor="middle" className="rb-lab">{SC_KO[k]} {price(fair[k], ccy)}</text>
        </g>
      ))}
      {fair.base != null && (
        <g>
          <line x1={x(fair.base)} x2={x(fair.base)} y1={30} y2={58} className="rb-base" />
          <text x={x(fair.base)} y={84} textAnchor="middle" className="rb-lab strong">기준 {price(fair.base, ccy)}</text>
        </g>
      )}
      <g>
        <path d={`M${x(p) - 6},12 L${x(p) + 6},12 L${x(p)},22 Z`} className="rb-price" />
        <line x1={x(p)} x2={x(p)} y1={22} y2={58} className="rb-price-line" />
        <text x={x(p)} y={9} textAnchor="middle" className="rb-lab strong">현재가 {price(p, ccy)}</text>
      </g>
    </svg>
  );
}

/** 과거 배수 추이: 하단~상단 띠, 중앙선, 지금 점. EV 는 연도별 막대 */
function BandChart({ band, cur, bars }: { band: Band; cur: number | null; bars?: boolean }) {
  const W = 340, H = 150, P = { l: 30, r: 10, t: 10, b: 20 };
  const vs = band.points.map((q) => q[1]).concat(cur != null ? [cur] : []);
  const ymax = Math.max(...vs) * 1.1, ymin = bars ? 0 : Math.max(0, Math.min(...vs) * 0.85);
  const y = (v: number) => P.t + (1 - (v - ymin) / (ymax - ymin)) * (H - P.t - P.b);
  const n = band.points.length;
  const x = (i: number) => P.l + (bars ? (i + 0.5) / (n + 1) : i / Math.max(1, n)) * (W - P.l - P.r);
  const ticks = [ymin, (ymin + ymax) / 2, ymax];
  const years = band.points.map((q) => q[0].slice(0, 4));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="bandchart" role="img" aria-label="과거 배수 추이">
      {ticks.map((t, i) => <g key={i}><line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} className="bc-grid" /><text x={P.l - 4} y={y(t) + 3} textAnchor="end" className="bc-tick">{t.toFixed(0)}</text></g>)}
      {band.low != null && <rect x={P.l} width={W - P.l - P.r} y={y(band.high!)} height={Math.max(1, y(band.low) - y(band.high!))} className="bc-band" />}
      {band.mid != null && <line x1={P.l} x2={W - P.r} y1={y(band.mid)} y2={y(band.mid)} className="bc-mid" />}
      {bars ? band.points.map((q, i) => (
        <g key={q[0]}>
          <rect x={x(i) - 12} width={24} y={y(q[1])} height={y(ymin) - y(q[1])} rx={3} className="bc-bar" />
          <text x={x(i)} y={y(q[1]) - 3} textAnchor="middle" className="bc-tick">{q[1].toFixed(1)}</text>
          <text x={x(i)} y={H - 6} textAnchor="middle" className="bc-tick">{q[0].slice(0, 4)}</text>
        </g>
      )) : (
        <>
          <path d={band.points.map((q, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(q[1]).toFixed(1)}`).join(" ")} className="bc-line" />
          {[0, Math.floor(n / 2), n - 1].map((i) => <text key={i} x={x(i)} y={H - 6} textAnchor="middle" className="bc-tick">{years[i]}</text>)}
        </>
      )}
      {cur != null && (() => {
        const cx = bars ? x(n) : W - P.r;
        return <g><circle cx={cx} cy={y(cur)} r={4.5} className="bc-now" /><text x={bars ? cx + 2 : cx - 6} y={bars ? y(cur) + 16 : y(cur) - 7} textAnchor={bars ? "middle" : "end"} className="bc-now-t">지금 {cur.toFixed(1)}</text></g>;
      })()}
    </svg>
  );
}

/** 비교: 가로축 배수, 점 하나 = 종목, 나는 큰 점, 중앙값 세로선 */
function DotStrip({ peers, field, median }: { peers: Peer[]; field: "per" | "ev"; median: number | null }) {
  const pts = peers.filter((p) => p[field] != null && p[field]! > 0).map((p) => ({ ...p, v: p[field]! }));
  if (pts.length < 2) return <p className="muted">비교할 종목이 2개 미만</p>;
  const cap = Math.min(Math.max(...pts.map((p) => p.v)), quant(pts.map((p) => p.v), 0.95) * 1.3);  // 극단값은 오른쪽 끝에 모음
  const W = 340, H = 118, L = 12, R = 12;
  const x = (v: number) => L + (Math.min(v, cap) / cap) * (W - L - R);
  const sorted = [...pts].sort((a, b) => a.v - b.v);
  const lane: number[] = [];
  const ys = sorted.map((p) => {  // 겹치면 위아래로 비켜 놓기
    let row = 0;
    while (lane[row] != null && x(p.v) - lane[row] < 9) row++;
    lane[row] = x(p.v);
    return { ...p, y: 58 + (row % 2 ? -1 : 1) * Math.ceil(row / 2) * 9 };
  });
  const me = ys.find((p) => p.me);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="dotstrip" role="img" aria-label="비교">
      <line x1={L} x2={W - R} y1={98} y2={98} className="bc-grid" />
      {[0, cap / 2, cap].map((t, i) => <text key={i} x={x(t)} y={112} textAnchor="middle" className="bc-tick">{t.toFixed(0)}{i === 2 && pts.some((p) => p.v > cap) ? "+" : ""}</text>)}
      {median != null && <g><line x1={x(median)} x2={x(median)} y1={14} y2={98} className="bc-mid" /><text x={x(median)} y={10} textAnchor="middle" className="bc-tick">중앙 {median.toFixed(1)}</text></g>}
      {ys.filter((p) => !p.me).map((p) => <circle key={p.key} cx={x(p.v)} cy={p.y} r={4} className="ds-dot"><title>{`${p.name} ${p.v.toFixed(1)}배`}</title></circle>)}
      {me && <g><circle cx={x(me.v)} cy={me.y} r={7} className="ds-me" /><text x={x(me.v)} y={me.y - 11} textAnchor="middle" className="bc-now-t">{me.name}</text></g>}
    </svg>
  );
}
const quant = (xs: number[], q: number) => { const s = [...xs].sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor((s.length - 1) * q))]; };

/** PEG 눈금: 0~3, 1 아래 싼 편, 2 위 비싼 편 */
function PegGauge({ peg }: { peg: number | null }) {
  const W = 340, x = (v: number) => 12 + (Math.min(Math.max(v, 0), 3) / 3) * (W - 24);
  return (
    <svg viewBox={`0 0 ${W} 46`} className="peg" role="img" aria-label="PEG">
      <rect x={x(0)} y={14} width={x(1) - x(0)} height={10} className="pg-cheap" rx={3} />
      <rect x={x(1)} y={14} width={x(2) - x(1)} height={10} className="pg-fair" />
      <rect x={x(2)} y={14} width={x(3) - x(2)} height={10} className="pg-rich" rx={3} />
      {[0, 1, 2, 3].map((t) => <text key={t} x={x(t)} y={40} textAnchor="middle" className="bc-tick">{t}{t === 3 ? "+" : ""}</text>)}
      <text x={x(0.5)} y={10} textAnchor="middle" className="bc-tick">싼 편</text>
      <text x={x(2.5)} y={10} textAnchor="middle" className="bc-tick">비싼 편</text>
      {peg != null && <path d={`M${x(peg) - 6},30 L${x(peg) + 6},30 L${x(peg)},22 Z`} className="rb-price" />}
    </svg>
  );
}

/** EV = 시가총액 + 부채 - 현금, 가로 막대 */
function EvStack({ ev, ccy }: { ev: A["ev"]; ccy: string }) {
  if (ev.ev == null || ev.market_cap == null) return <p className="muted">{ev.issue || "자료 없음"}</p>;
  const debt = ev.debt ?? 0, cash = ev.cash ?? 0;
  const total = ev.market_cap + debt;
  const W = 340, sx = (v: number) => (v / total) * (W - 20);
  return (
    <>
      <svg viewBox={`0 0 ${W} 64`} className="evstack" role="img" aria-label="EV 구성">
        <rect x={10} y={8} width={sx(ev.market_cap)} height={18} className="ev-cap" rx={3} />
        <rect x={10 + sx(ev.market_cap)} y={8} width={Math.max(1, sx(debt))} height={18} className="ev-debt" />
        <rect x={10 + sx(total) - sx(Math.min(cash, total))} y={32} width={Math.max(1, sx(Math.min(cash, total)))} height={10} className="ev-cash" rx={2} />
        <line x1={10 + sx(ev.ev)} x2={10 + sx(ev.ev)} y1={4} y2={48} className="rb-base" />
        <text x={Math.min(10 + sx(ev.ev), W - 10)} y={60} textAnchor={10 + sx(ev.ev) > W - 60 ? "end" : "middle"} className="rb-lab strong">EV {big(ev.ev, ccy)}</text>
      </svg>
      <table className="mini"><tbody>
        <tr><th><i className="sw ev-cap" />시가총액</th><td>{big(ev.market_cap, ccy)}</td></tr>
        <tr><th><i className="sw ev-debt" />+ 부채</th><td>{big(debt, ccy)}</td></tr>
        <tr><th><i className="sw ev-cash" />- 현금, 단기 투자</th><td>{big(cash, ccy)}</td></tr>
        <tr><th>= EV ÷ EBITDA {big(ev.ebitda, ccy)}</th><td><b>{xx(ev.multiple)}</b></td></tr>
      </tbody></table>
    </>
  );
}

function PerSteps({ a, basis, epsUsed, base, fair }: { a: A; basis: string; epsUsed: number | null; base: number | null; fair: number | null }) {
  const c = a.currency, qs = a.per.quarters;
  const method = a.per.method.map((x) => (x === "gaap" ? "GAAP (회계 기준 그대로)" : x === "normalized" ? "조정 EPS (non-GAAP)" : x)).join(", ");
  return (
    <>
      {qs.length > 0 && (
        <div className="quarters">
          {qs.map((q) => (
            <div key={q.quarter} className="q">
              <small>{q.quarter.slice(2, 4)}.{q.quarter.slice(5, 7)} 분기</small>
              <b>{eps(q.actual, c)}</b>
              {q.surprise != null && <small className={tone(q.surprise)}>예상 대비 {sp(q.surprise * 100, 1)}</small>}
            </div>
          ))}
        </div>
      )}
      <ol className="steps">
        {a.per.eps_ttm != null && <li><span>최근 4분기 EPS 합</span><span>{qs.map((q) => eps(q.actual, c)).join(" + ")} = <b>{eps(a.per.eps_ttm, c)}</b></span></li>}
        {a.per.current != null && <li><span>non-GAAP PER</span><span>현재가 {price(a.price, c)} ÷ {eps(a.per.eps_ttm, c)} = <b>{xx(a.per.current)}</b></span></li>}
        <li><span>곱하는 EPS</span><span>{BASIS_KO[basis]} <b>{eps(epsUsed, c)}</b>{basis !== "ttm" && a.per.analysts[basis] ? ` (애널리스트 ${a.per.analysts[basis]}명 평균)` : ""} <span className="muted">표 위 '적정주가 기준' 에서 바꿈</span></span></li>
        <li><span>적정주가 (기준)</span><span>{base != null ? base.toFixed(1) : "-"} x {eps(epsUsed, c)} = <b>{price(fair, c)}</b> {fair != null && <span className={tone(fair - a.price)}>(현재가 대비 {sp((fair / a.price - 1) * 100, 1)})</span>}</span></li>
      </ol>
      {method && <p className="an-note">EPS 방식: {method}. Yahoo 가 회사마다 비교 기준을 표시 (대부분 조정 EPS)</p>}
    </>
  );
}

function EvSteps({ a, base, fair }: { a: A; base: number | null; fair: number | null }) {
  const c = a.currency, e = a.ev;
  const fairEv = base != null && e.ebitda ? base * e.ebitda : null;
  return (
    <>
      <details className="explain">
        <summary>EV/EBITDA 란 (누르면 설명)</summary>
        <ul>
          <li><b>EV (기업가치)</b> = 시가총액 + 부채 - 현금. 회사를 통째로 사면 빚은 떠안고 현금은 가져가므로, 실제로 치르는 값</li>
          <li><b>EBITDA</b> = 영업이익 + 감가상각비. 이자, 세금, 설비 감가상각 전에 사업이 버는 현금에 가까운 이익</li>
          <li><b>EV/EBITDA</b> = 사업이 버는 현금의 몇 배에 회사 전체가 거래되는지. 빚이 많은 회사와 적은 회사, 세율, 감가상각 방식이 달라도 같은 잣대로 비교 가능</li>
          <li>PER 과 차이: PER 은 주주 몫 이익 (빚, 이자, 일회성 손익에 흔들림). EV/EBITDA 는 빚까지 포함한 사업 전체 기준이라 인수합병, 설비 많은 업종 (반도체, 통신, 에너지) 에서 많이 씀</li>
          <li>약점: 설비 투자가 계속 큰 회사는 EBITDA 가 실제 현금보다 커 보임. 은행, 보험은 의미 없음</li>
        </ul>
      </details>
      <ol className="steps">
        <li><span>EV</span><span>시가총액 {big(e.market_cap, c)} + 부채 {big(e.debt ?? 0, c)} - 현금 {big(e.cash ?? 0, c)} = <b>{big(e.ev, c)}</b></span></li>
        <li><span>EBITDA (4분기 합)</span><span>{e.ebitda_q.map((q) => big(q[1], c)).join(" + ")} = <b>{big(e.ebitda, c)}</b></span></li>
        <li><span>지금 EV/EBITDA</span><span>{big(e.ev, c)} ÷ {big(e.ebitda, c)} = <b>{xx(e.multiple)}</b></span></li>
        <li><span>적정 EV</span><span>기준 {base != null ? base.toFixed(1) : "-"} x {big(e.ebitda, c)} = <b>{big(fairEv, c)}</b></span></li>
        <li><span>적정 시가총액</span><span>{big(fairEv, c)} - 순차입금 {big(e.net_debt, c)} = <b>{big(fairEv != null ? fairEv - (e.net_debt ?? 0) : null, c)}</b></span></li>
        <li><span>적정주가</span><span>÷ 주식 수 {e.shares ? Math.round(e.shares).toLocaleString("ko-KR") : "-"} = <b>{price(fair, c)}</b> {fair != null && <span className={tone(fair - a.price)}>(현재가 대비 {sp((fair / a.price - 1) * 100, 1)})</span>}</span></li>
      </ol>
    </>
  );
}

/** 지금 판단을 남기고, 지난 판단이 맞았는지 */
function NoteBox({ a, itemId, method, mult, fair, sc, metric, metricLabel, onChange }: {
  a: A; itemId: number; method: Method; mult: number | null; fair: number | null; sc: Record<string, number | null>; metric: number | null; metricLabel: string; onChange: () => void;
}) {
  const [memo, setMemo] = useState("");
  const [busy, setBusy] = useState(false);
  const add = async () => {
    if (mult == null || fair == null) return;
    setBusy(true);
    try {
      await api("/watch/notes", { method: "POST", json: { item_id: itemId, method: method === "per" ? "per" : "ev_ebitda", multiple: mult, metric, metric_label: metricLabel, price_at: a.price, fair, scenarios: sc, memo } });
      setMemo(""); onChange();
    } finally { setBusy(false); }
  };
  const c = a.currency;
  return (
    <section className="an-sec">
      <h4>내 판단 기록 <span className="muted">왜 이 배수인지 남기면, 나중에 맞았는지 자동으로 채점</span></h4>
      <div className="an-note-add">
        <input value={memo} onChange={(e) => setMemo(e.target.value)} placeholder="이유 (예: AI 수요로 과거 상단 배수 정당, 내년 EPS 예상 보수적)" />
        <button onClick={add} disabled={busy || mult == null || fair == null}>
          지금 판단 기록 ({method === "per" ? "PER" : "EV/EBITDA"} {mult != null ? mult.toFixed(1) : "-"}배, 적정주가 {price(fair, c)})
        </button>
      </div>
      {a.notes.length > 0 && (
        <div className="table-wrap"><table className="stats wide mini-notes">
          <thead><tr><th>기록일</th><th>방식</th><th className="num">준 배수</th><th className="num">그때 가격</th><th className="num">적정주가</th><th className="num">지금</th><th className="num">기록 후</th><th>결과</th><th>이유</th><th></th></tr></thead>
          <tbody>{a.notes.map((n) => (
            <tr key={n.id}>
              <td>{n.date}</td><td>{n.method_ko}</td><td className="num">{xx(n.multiple)}</td><td className="num">{price(n.price_at, c)}</td>
              <td className="num">{price(n.fair, c)} <small className="muted">{n.view}</small></td><td className="num">{price(n.now, c)}</td>
              <td className={`num ${tone(n.ret)}`}>{sp(n.ret, 1)}</td>
              <td>{n.reached ? <span className="badge ok-b">도달 {n.reached.slice(5)}</span> : <span className="badge">아직 (적정주가까지 {sp(n.gap, 1)})</span>}</td>
              <td className="wrap muted">{n.memo}</td>
              <td><button className="link danger" onClick={() => api(`/watch/notes/${n.id}`, { method: "DELETE" }).then(onChange)}>지우기</button></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </section>
  );
}
