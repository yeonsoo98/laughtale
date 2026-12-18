import { useState } from "react";
import { Knob, LearnPage } from "../../components/LearnPage";
import { pct0, useZig } from "../../lib/levdata";

function Example() {
  const [days, setDays] = useState(60);
  const [move, setMove] = useState(2);
  const [lev, setLev] = useState(-2);
  const z = useZig(days, move / 100, lev);
  return (
    <>
      <Knob label="날 수" value={days} onChange={setDays} min={10} max={250} step={10} unit="일" />
      <Knob label="하루 오르내림" value={move} onChange={setMove} min={1} max={6} step={0.5} unit="%" />
      <Knob label="배수 (마이너스 = 인버스)" value={lev} onChange={setLev} min={-3} max={-1} step={1} unit="배" />
      {z && <div className="lp-split">
        <div><span>지수</span><b>{pct0(z.index)}</b></div>
        <div><span>기대 (지수 x {lev})</span><b>{pct0(z.naive)}</b></div>
        <div><span>실제 {lev}배</span><b className={z.leveraged < 0 ? "down" : ""}>{pct0(z.leveraged)}</b></div>
      </div>}
      <p className="hint">지수가 조금 내려 제자리 근처여도 인버스 역시 매일 복리 탓에 줄어듦</p>
    </>
  );
}

export default function InverseEtf() {
  return (
    <LearnPage
      id="inverse-etf"
      one="인버스 ETF 는 지수의 하루 수익률을 반대로(-1배, -2배) 따라가는 ETF. 지수가 하루 1% 내리면 -1배 인버스는 약 1% 오름"
      figure={<svg className="lp-fig" viewBox="0 0 560 120" role="img" aria-label="지수가 하루 1% 오르면 인버스는 1% 내리고, -2배는 2% 내림">
        {[["지수", 1, "#9aa2ad"], ["인버스 -1배", -1, "#0a6b4f"], ["-2배", -2, "#085540"]].map(([n, v, c], i) => (
          <g key={n as string} transform={`translate(${30 + i * 180},0)`}>
            <rect x="40" y={(v as number) > 0 ? 60 - (v as number) * 22 : 60} width="44" height={Math.abs(v as number) * 22} fill={c as string} rx="3" />
            <line x1="20" x2="104" y1="60" y2="60" stroke="#9aa2ad" />
            <text x="62" y="116" textAnchor="middle" fontSize="13" fill="#39424e">{n as string} {(v as number) > 0 ? "+" : ""}{v as number}%</text>
          </g>))}
      </svg>}
      mine={<p>하락에 대비하려고 인버스를 오래 들고 있으면, 지수가 오르내리며 제자리일 때도 줄어듦. 하락을 맞혀야 벌 수 있고, 지수는 길게 보면 오른 기간이 더 많았음</p>}
      example={<Example />}
      traps={[
        <><b>'-2배 = 곱버스'도 레버리지 상품.</b> 사전교육, 기본예탁금 대상이고 변동성 끌림이 2배 이상으로 커짐</>,
        <><b>지수가 오르면 끝없이 잃을 수 있음.</b> 지수 상승에는 한계가 없어 오래 들수록 위험</>,
        <>-1배 인버스는 국내 사전교육 대상이 아님 (-2배는 대상)</>,
      ]}
      sources={[{ name: "laughtale 계산 (매일 복리)" }, { name: "금융투자교육원 레버리지 ETP 사전교육 안내", url: "https://www.kifin.or.kr/course/active/detail.do?courseActiveSeq=30364&courseMasterSeq=2259" }]}
      asof="2026-12-18"
    />
  );
}
