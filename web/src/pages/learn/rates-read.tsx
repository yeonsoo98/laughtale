import { useState } from "react";
import { LearnPage } from "../../components/LearnPage";
import { SeriesChart } from "../../components/SeriesChart";
import { pp, RATE_COLORS, useRates } from "../../lib/bonddata";

function Chart({ years }: { years: number }) {
  const { d, error } = useRates("KTB3Y,KTB10Y,UST2Y,UST10Y", years);
  if (error) return <div className="error">{error}</div>;
  if (!d) return <div className="skel" style={{ height: 260 }} />;
  return (
    <>
      {d.series.length > 0 && <SeriesChart label={`국채 금리 최근 ${years}년`} fmt={(v) => pp(v, 1)}
        lines={d.series.map((s) => ({ name: s.name, color: RATE_COLORS[s.key] ?? "#39424e", points: s.points, dash: s.key.endsWith("2Y") || s.key.endsWith("3Y") }))} />}
      {d.unavailable.length > 0 && <p className="lp-pending">{d.unavailable.map((u) => `${u.name}: ${u.why}`).join(", ")}</p>}
      <p className="hint">출처: {[...new Set(d.series.map((s) => s.source))].join(", ")}. {d.series[0]?.asof} 기준</p>
    </>
  );
}

export default function RatesRead() {
  const [years, setYears] = useState(5);
  return (
    <LearnPage
      id="rates-read"
      one="국채 금리는 나라가 돈을 빌릴 때 내는 이자. 3년물은 기준금리 예상을, 10년물은 긴 시간의 성장과 물가 예상을 많이 반영함"
      figure={<><div className="seg" style={{ marginBottom: 10 }}>{[1, 5, 20].map((y) => <button key={y} className={y === years ? "on" : ""} onClick={() => setYears(y)}>{y}년</button>)}</div><Chart years={years} /></>}
      mine={<>
        <p>대출 금리, 예금 금리, 채권 ETF 값이 모두 국채 금리와 함께 움직임. 국채 금리가 오르면 새로 드는 예금 이자는 올라가고, 가진 채권 ETF 값은 내려감</p>
        <p>보는 곳: 한국은 한국은행 경제통계시스템(ECOS), 미국은 연준 H.15 발표. 이 화면도 같은 원자료</p>
      </>}
      example={<p>예: 10년 국채 금리가 3.5% 라면, 나라에 10년 동안 돈을 빌려줄 때 해마다 약 3.5% 이자를 받는다는 뜻. 같은 날 은행 1년 예금 금리, 내 대출 금리와 나란히 놓고 비교해 보기</p>}
      traps={[
        <><b>금리는 '연' 기준.</b> 3.5% 는 1년 이자율. 몇 년 동안 받는지에 따라 총 이자가 달라짐</>,
        <><b>한 날의 움직임에 의미 두지 않기.</b> 하루 0.05%p 변화는 흔함. 몇 달 단위의 흐름을 보기</>,
        <>한국과 미국 금리 차이는 환율에도 영향을 줌. 미국 금리가 더 높으면 달러로 돈이 몰리는 경향이 있지만 늘 그렇지는 않음</>,
      ]}
      sources={[{ name: "한국은행 ECOS (국고채 3년, 10년)", url: "https://ecos.bok.or.kr" }, { name: "연준 H.15 (미국 국채)", url: "https://www.federalreserve.gov/releases/h15/" }]}
      asof="오늘"
    />
  );
}
