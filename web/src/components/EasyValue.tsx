import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { price as fmtPrice } from "../lib/num";

type Easy = {
  verdict: "low" | "fair" | "high" | null; why: string; price: number; currency: string; price_date: string; from: string | null; analysts: number | null;
  per?: number; eps?: number; months?: number; per_low: number; per_mid: number; per_high: number; low: number; mid: number; high: number; next: number | null;
};
const TITLE = { low: "평소보다 싼 편", fair: "평소 수준", high: "평소보다 비싼 편" };

/** 지금 가격이 적당한지. 과거에 이 회사가 받던 가격 범위와 비교 */
export function EasyValue({ provider, symbol, name }: { provider: string; symbol: string; name: string }) {
  const [r, setR] = useState<Easy | null>(null);
  const [error, setError] = useState("");
  const [mult, setMult] = useState(0);
  useEffect(() => {
    let live = true;
    setR(null); setError("");
    api<Easy>(`/valuation/easy?provider=${provider}&symbol=${encodeURIComponent(symbol)}`)
      .then((x) => { if (live) { setR(x); setMult(Math.round(x.per_mid ?? 0)); } }).catch((e) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [provider, symbol]);

  if (error) return <div className="error">{error}</div>;
  if (!r) return <div><p className="muted">{name} 실적과 10년 치 가격을 읽는 중. 처음 보는 종목은 10초쯤 걸림</p><div className="skel" style={{ height: 260 }} /></div>;
  const won = (v: number) => (r.currency === "KRW" ? `${fmtPrice(v, "KRW")}원` : `$${fmtPrice(v, r.currency)}`);
  if (!r.verdict) return <div className="ez"><h3 className="ez-title">판단하기 어려운 종목</h3><p className="ez-say">{r.why}</p></div>;

  const marks = [r.low, r.high, r.price, r.next ?? r.mid];
  const lo = Math.min(...marks) * 0.9, hi = Math.max(...marks) * 1.06;
  const at = (v: number) => Math.min(98, Math.max(2, ((v - lo) / (hi - lo)) * 100));
  const fair = mult * (r.eps ?? 0), gap = (fair / r.price - 1) * 100;
  return (
    <div className="ez">
      <p className="muted">{name}, 지금 {won(r.price)} ({r.price_date.replaceAll("-", ". ")})</p>
      <h3 className={`ez-title ${r.verdict}`}>{TITLE[r.verdict]}</h3>
      <p className="ez-say">지금 가격은 이 회사가 1년에 버는 돈의 <b>{r.per!.toFixed(0)}배</b>. {r.from?.slice(0, 4)}년부터 보면 대체로 {r.per_low.toFixed(0)}~{r.per_high.toFixed(0)}배에 거래됨</p>
      <div className="ez-range" role="img" aria-label={`평소 가격 범위 ${won(r.low)}에서 ${won(r.high)}, 지금 ${won(r.price)}`}>
        <span className="ez-now" style={{ left: `${at(r.price)}%` }}>지금 {won(r.price)}</span>
        <i className="track" /><i className="band" style={{ left: `${at(r.low)}%`, width: `${at(r.high) - at(r.low)}%` }} /><i className="dot" style={{ left: `${at(r.price)}%` }} />
      </div>
      <div className="ez-cells">
        <div><span>이보다 낮으면 싼 편</span><b>{won(r.low)}</b></div><div><span>평소 가운데</span><b>{won(r.mid)}</b></div><div><span>이보다 높으면 비싼 편</span><b>{won(r.high)}</b></div>
      </div>
      {r.next && <p className="ez-say">증권사 예상대로 내년에 벌고 평소 배수를 받으면 <b>{won(r.next)}</b>{r.analysts ? ` (${r.analysts}명 예상 평균)` : ""}. 예상은 자주 빗나감</p>}
      <details className="manual"><summary>직접 바꿔 보기</summary>
        <label className="calc-row"><span><b>몇 배가 적당하다고 보는지</b><small>빠르게 크는 회사는 높게, 천천히 크는 회사는 낮게</small></span><strong>{mult}배</strong>
          <input type="range" min={1} max={Math.ceil(Math.max(r.per_high, r.per!) * 1.4)} value={mult} style={{ "--p": `${(mult / Math.ceil(Math.max(r.per_high, r.per!) * 1.4)) * 100}%` } as React.CSSProperties} onChange={(e) => setMult(Number(e.target.value))} aria-label="적당한 배수" /></label>
        <p className="ez-say">{mult}배 x 1주당 1년 이익 {won(r.eps!)} = <b>{won(fair)}</b>. 지금보다 {Math.abs(gap).toFixed(0)}% {gap >= 0 ? "높음" : "낮음"}</p>
      </details>
      <p className="hint">싼 편이라고 오르는 것은 아님. 회사 사정이 나빠져 싸졌을 수 있음. 이익이 들쭉날쭉한 회사(반도체, 자동차, 조선)는 이 방법이 잘 안 맞음</p>
    </div>
  );
}
