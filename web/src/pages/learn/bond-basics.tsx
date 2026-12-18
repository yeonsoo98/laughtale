import { useState } from "react";
import { Link } from "react-router-dom";
import { Knob, LearnPage } from "../../components/LearnPage";
import { useBondCalc } from "../../lib/bonddata";

/** 이자와 원금이 언제 얼마 들어오는지 막대로 */
function Flows({ coupon, years }: { coupon: number; years: number }) {
  const n = years, w = 520 / n, c = coupon * 100;
  const h = (v: number) => (v / (100 + c)) * 110;
  return (
    <svg className="lp-fig" viewBox="0 0 560 160" role="img" aria-label={`${years}년 동안 해마다 이자 ${c}원, 마지막 해에 원금 100원을 함께 받음`}>
      {Array.from({ length: n }, (_, i) => {
        const last = i === n - 1, x = 20 + i * w + w * 0.2;
        return <g key={i}>
          <rect x={x} y={130 - h(c)} width={w * 0.6} height={h(c)} fill="#0a6b4f" rx="2" />
          {last && <rect x={x} y={130 - h(c) - h(100)} width={w * 0.6} height={h(100)} fill="#b4bac3" rx="2" />}
          <text x={x + w * 0.3} y={148} fontSize="11" fill="#6a7380" textAnchor="middle">{i + 1}년</text>
        </g>;
      })}
      <text x="20" y="14" fontSize="12" fill="#085540">초록: 이자 {c.toFixed(1)}원</text>
      <text x="160" y="14" fontSize="12" fill="#6a7380">회색: 만기에 돌려받는 원금 100원</text>
    </svg>
  );
}

function Example() {
  const [coupon, setCoupon] = useState(3);
  const [ytm, setYtm] = useState(4);
  const [years, setYears] = useState(5);
  const d = useBondCalc(coupon / 100, ytm / 100, years, 0);
  return (
    <>
      <Knob label="표면금리 (해마다 주는 이자)" value={coupon} onChange={setCoupon} min={0} max={8} step={0.5} unit="%" />
      <Knob label="지금 시장 금리 (같은 만기)" value={ytm} onChange={setYtm} min={0} max={8} step={0.25} unit="%" />
      <Knob label="남은 기간" value={years} onChange={setYears} min={1} max={30} step={1} unit="년" />
      {d && <div className="lp-split">
        <div><span>액면</span><b>100원</b></div>
        <div><span>지금 값</span><b>{d.price.toFixed(2)}원</b></div>
        <div><span>{d.price < 100 ? "싸게 거래" : d.price > 100 ? "비싸게 거래" : "액면 그대로"}</span><b>{(d.price - 100 >= 0 ? "+" : "") + (d.price - 100).toFixed(2)}원</b></div>
      </div>}
      <p className="hint">시장 금리가 표면금리보다 높으면 이 채권은 액면보다 싸게, 낮으면 비싸게 거래됨. 이자는 1년에 두 번 나눠 받는다고 계산</p>
    </>
  );
}

export default function BondBasics() {
  const [c, setC] = useState(3), [y, setY] = useState(5);
  return (
    <LearnPage
      id="bond-basics"
      one="채권은 나라나 회사에 돈을 빌려주고 받는 증서. 만기까지 정해진 이자를 받고, 만기에 원금을 돌려받음"
      figure={<><Flows coupon={c / 100} years={y} />
        <div className="lp-row2"><Knob label="이자" value={c} onChange={setC} min={1} max={8} step={1} unit="%" /><Knob label="만기" value={y} onChange={setY} min={2} max={10} step={1} unit="년" /></div></>}
      mine={<>
        <p>예금과 비슷하지만 만기 전에 시장에서 사고팔 수 있고, 그때 값이 매일 바뀜. 나라가 빌리면 국채(국고채), 회사가 빌리면 회사채</p>
        <p>사회초년생이 채권을 만나는 곳은 주로 연금 계좌의 채권 ETF. IRP 는 30% 이상을 안전자산으로 둬야 해서 채권형을 함께 담는 경우가 많음 (<Link to="/learn/irp-bond">IRP 70% 규칙</Link>)</p>
      </>}
      example={<Example />}
      traps={[
        <><b>원금 보장이 아님.</b> 만기까지 들고 있으면 약속한 돈을 받지만(빌린 곳이 망하지 않는다면), 중간에 팔면 그날 값으로 받음</>,
        <><b>빌린 곳의 신용.</b> 이자가 높은 회사채는 그만큼 못 갚을 위험이 큼. 국채는 그 나라가 갚음</>,
        <>채권 ETF 는 만기가 없음. 여러 채권을 계속 바꿔 담아서, 금리가 오르면 값이 내려간 채 회복을 기다려야 할 수 있음</>,
      ]}
      sources={[{ name: "laughtale 계산 (표준 채권 가격식, 연 2회 이자)" }]}
      asof="2026-12-18"
    />
  );
}
