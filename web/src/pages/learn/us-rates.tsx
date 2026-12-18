import { useState } from "react";
import { Link } from "react-router-dom";
import { LearnPage } from "../../components/LearnPage";
import { SeriesChart } from "../../components/SeriesChart";
import { pp, RATE_COLORS, useRates, type RateSeries } from "../../lib/bonddata";

/** 지금 값과 1년 전 값 (같은 표에서 바로 비교) */
function Now({ series }: { series: RateSeries[] }) {
  const ago = (s: RateSeries) => {
    const last = s.points.at(-1); if (!last) return null;
    const t = Date.parse(last.date) - 365 * 864e5;
    return s.points.reduce((a, b) => (Math.abs(Date.parse(b.date) - t) < Math.abs(Date.parse(a.date) - t) ? b : a));
  };
  return (
    <div className="table-wrap">
      <table className="lp-table">
        <thead><tr><th>만기</th><th>지금</th><th>1년 전</th><th>변화</th></tr></thead>
        <tbody>{series.map((s) => { const l = s.points.at(-1)!, a = ago(s)!, d = l.value - a.value; return (
          <tr key={s.key}><td>{s.name.replace("미국 국채 ", "")}</td><td><b>{pp(l.value)}</b></td><td>{pp(a.value)}</td><td className={d > 0 ? "up" : d < 0 ? "down" : ""}>{d > 0 ? "+" : ""}{d.toFixed(2)}%p</td></tr>
        ); })}</tbody>
      </table>
    </div>
  );
}

export default function UsRates() {
  const [years, setYears] = useState(5);
  const { d, error } = useRates("UST3M,UST2Y,UST10Y,UST30Y", years);
  const asof = d?.series[0]?.asof;
  return (
    <LearnPage
      id="us-rates"
      one="미국 국채 금리는 만기마다 다름: 3개월은 지금 기준금리, 2년은 앞으로 2년의 기준금리 예상, 10년은 긴 시간의 성장과 물가 예상을 주로 반영"
      figure={<>
        <div className="seg" style={{ marginBottom: 10 }}>{[2, 5, 20, 50].map((y) => <button key={y} className={y === years ? "on" : ""} onClick={() => setYears(y)}>{y}년</button>)}</div>
        {error ? <div className="error">{error}</div> : d ? <SeriesChart label={`미국 국채 금리 최근 ${years}년`} fmt={(v) => pp(v, 1)}
          lines={d.series.filter((s) => s.key !== "UST30Y").map((s) => ({ name: s.name.replace("미국 국채 ", ""), color: RATE_COLORS[s.key], points: s.points, dash: s.key === "UST3M" }))} /> : <div className="skel" style={{ height: 240 }} />}
      </>}
      mine={<>
        <p>미국 금리는 한국에 사는 내 돈에도 닿음: 미국 금리가 한국보다 높으면 달러로 돈이 몰려 환율이 오르는 경향, 환헤지 비용도 커짐 (<Link to="/learn/fx-hedge">환노출과 환헤지</Link>)</p>
        <p>미국 주식은 금리가 빠르게 오를 때 값이 눌리는 경우가 많았음. 2022년이 대표적</p>
      </>}
      example={d ? <><Now series={d.series} /><p className="hint">출처: 연준 H.15, {asof} 기준. 연 이자율</p></> : <div className="skel" style={{ height: 160 }} />}
      traps={[
        <><b>'미국 금리'가 하나가 아님.</b> 뉴스의 기준금리(연준이 정함)와 시장에서 매일 움직이는 국채 금리는 다름. 2년물은 기준금리 예상을 미리 반영해 먼저 움직이는 편</>,
        <><b>금리 예측은 자주 틀림.</b> 시장 금리에는 이미 많은 사람의 예상이 들어 있어, 맞히려 하기보다 지금 수준을 아는 용도로 보기</>,
        <>그래프 값은 연 이자율(%). 0.25%p 같은 변화는 % 가 아니라 %p(퍼센트포인트)</>,
      ]}
      sources={[{ name: "연준 H.15 (미국 국채 금리)", url: "https://www.federalreserve.gov/releases/h15/" }]}
      asof={asof ?? "오늘"}
    />
  );
}
