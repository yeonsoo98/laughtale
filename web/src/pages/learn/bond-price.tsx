import { useState } from "react";
import { Knob, LearnPage } from "../../components/LearnPage";
import { SeriesChart } from "../../components/SeriesChart";
import { pp, RATE_COLORS, useBondCalc, useRates } from "../../lib/bonddata";

function Chart() {
  const { d, error } = useRates("UST10Y", 30);
  if (error) return <div className="error">{error}</div>;
  if (!d) return <div className="skel" style={{ height: 240 }} />;
  const s = d.series[0];
  return s ? <>
    <SeriesChart label="미국 국채 10년 금리, 최근 30년" fmt={(v) => pp(v, 1)} lines={[{ name: s.name, color: RATE_COLORS.UST10Y, points: s.points }]} />
    <p className="hint">금리가 내려간 시기(1990~2020년)에는 이미 가진 채권 값이 올랐고, 2022년처럼 빠르게 오를 때는 크게 내렸음. 출처: {s.source}, {s.asof}</p>
  </> : <p className="muted">{d.unavailable[0]?.why}</p>;
}

function Example() {
  const [dy, setDy] = useState(1);
  const d = useBondCalc(0.03, 0.03, 10, dy / 100);
  return (
    <>
      <Knob label="시장 금리 변화" value={dy} onChange={setDy} min={-3} max={3} step={0.25} unit="%p" />
      {d && <div className="lp-split">
        <div><span>10년 채권 지금 값</span><b>100원</b></div>
        <div><span>금리 {dy >= 0 ? "+" : ""}{dy}%p 뒤</span><b>{d.after.toFixed(1)}원</b></div>
        <div><span>값 변화</span><b className={d.exact > 0 ? "up" : d.exact < 0 ? "down" : ""}>{(d.exact * 100).toFixed(1)}%</b></div>
      </div>}
      <p className="hint">표면금리 3%, 남은 10년 채권. 금리가 오르면 새로 나오는 채권이 이자를 더 주므로, 이자가 적은 옛 채권은 값을 낮춰야 팔림</p>
    </>
  );
}

export default function BondPrice() {
  return (
    <LearnPage
      id="bond-price"
      one="시장 금리가 오르면 이미 있는 채권 값은 내려가고, 금리가 내리면 올라감. 시소처럼 반대로 움직임"
      figure={<Chart />}
      mine={<p>채권 ETF 를 가지고 있다면 뉴스의 "국채 금리 급등"은 내 채권 ETF 값이 내려갔다는 뜻. 반대로 금리가 내릴 때는 이자에 더해 값이 오른 몫도 생김</p>}
      example={<Example />}
      traps={[
        <><b>금리가 오르면 손해만 있는 건 아님.</b> 값은 내려가지만 그 뒤로는 더 높은 이자를 받음. 오래 들고 있으면 높아진 이자가 손실을 조금씩 메움</>,
        <><b>금리 방향을 맞히기는 어려움.</b> 전문가 예측도 자주 틀림. 채권은 맞히려는 용도보다 주식과 다르게 움직이는 몫으로 담는 경우가 많음</>,
        <>그래프는 미국 국채 금리. 한국 국고채 금리도 큰 흐름은 비슷하지만 수준과 시기가 다름</>,
      ]}
      sources={[{ name: "연준 H.15 (미국 국채 금리)", url: "https://www.federalreserve.gov/releases/h15/" }, { name: "laughtale 계산 (표준 채권 가격식)" }]}
      asof="오늘"
    />
  );
}
