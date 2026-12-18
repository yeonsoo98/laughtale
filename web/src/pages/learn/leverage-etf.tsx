import { useState } from "react";
import { Link } from "react-router-dom";
import { Knob, LearnPage } from "../../components/LearnPage";

function Day({ move }: { move: number }) {
  const bars = [["지수", move], ["2배", move * 2], ["3배", move * 3]] as const;
  const max = Math.max(9, Math.abs(move * 3));
  return (
    <div className="dur-bars">
      {bars.map(([n, v]) => <div key={n}><span>{n}</span><i className={v < 0 ? "neg" : "pos"} style={{ width: `${(Math.abs(v) / max) * 100}%` }} /><b>{v > 0 ? "+" : ""}{v.toFixed(1)}%</b><em>하루</em></div>)}
      <p className="hint">하루 동안은 정확히 배수만큼 움직이도록 설계됨 (보수와 비용 조금 제외)</p>
    </div>
  );
}

function Example() {
  const [money, setMoney] = useState(100);
  const [move, setMove] = useState(-10);
  const one = money * (1 + move / 100), three = money * Math.max(0, 1 + (3 * move) / 100);
  return (
    <>
      <Knob label="넣은 돈" value={money} onChange={setMoney} min={10} max={1000} step={10} unit="만원" />
      <Knob label="지수가 하루에" value={move} onChange={setMove} min={-33} max={20} step={1} unit="%" />
      <div className="lp-split">
        <div><span>지수 ETF</span><b className={move < 0 ? "down" : "up"}>{one.toFixed(0)}만원</b></div>
        <div><span>3배 ETF</span><b className={move < 0 ? "down" : "up"}>{three.toFixed(0)}만원</b></div>
        <div><span>원래대로 돌아가려면 3배가</span><b>{three > 0 ? `${((money / three - 1) * 100).toFixed(0)}% 올라야` : "회복 불가"}</b></div>
      </div>
      <p className="hint">하루 -10% 면 3배는 -30%. 다시 100만원이 되려면 지수는 +11% 면 되지만 3배 ETF 는 +43% 가 필요함</p>
    </>
  );
}

export default function LeverageEtf() {
  const [move, setMove] = useState(3);
  return (
    <LearnPage
      id="leverage-etf"
      one="레버리지 ETF 는 지수의 '하루' 수익률을 2배, 3배로 따라가는 ETF. 지수가 하루 1% 오르면 3배 ETF 는 약 3% 오르고, 1% 내리면 약 3% 내림"
      figure={<><Day move={move} /><Knob label="지수가 하루에" value={move} onChange={setMove} min={-5} max={5} step={0.5} unit="%" /></>}
      mine={<>
        <p>오를 때 3배라서 끌리지만, 내릴 때도 3배. 그리고 '하루' 기준이라 몇 달, 몇 년 지나면 지수 수익률의 3배와 크게 달라짐 (<Link to="/learn/vol-drag">변동성 끌림</Link>)</p>
        <p>국내에서 사려면 사전교육과 기본예탁금이 필요하고 IRP 에서는 살 수 없음 (<Link to="/learn/leverage-rules">국내 규제</Link>)</p>
      </>}
      example={<Example />}
      traps={[
        <><b>잃은 뒤 회복이 훨씬 어려움.</b> 30% 잃으면 43% 올라야, 50% 잃으면 100% 올라야 제자리</>,
        <><b>오래 들고 있으라고 만든 상품이 아님.</b> 운용사 설명서도 하루 단위 목표라고 밝힘. 기간 수익률은 지수 x 3 이 아님</>,
        <>빌린 돈의 이자, 보수(1년 1% 안팎)가 매일 빠짐. 금리가 높을수록 비용이 큼</>,
      ]}
      sources={[{ name: "laughtale 계산 (하루 수익률 x 배수)" }]}
      asof="2026-12-18"
    />
  );
}
