import { useState } from "react";
import { Knob, LearnPage } from "../../components/LearnPage";
import { useBondCalc } from "../../lib/bonddata";

function Bars({ dy }: { dy: number }) {
  const d = useBondCalc(0.03, 0.03, 10, dy / 100);
  if (!d) return <div className="skel" style={{ height: 200 }} />;
  const max = Math.max(...d.by_years.map((b) => Math.abs(b.change)));
  return (
    <div className="dur-bars">
      {d.by_years.map((b) => (
        <div key={b.years}><span>{b.years}년</span><i style={{ width: `${(Math.abs(b.change) / max) * 100}%` }} className={b.change < 0 ? "neg" : "pos"} /><b>{(b.change * 100).toFixed(1)}%</b><em>듀레이션 {b.modified.toFixed(1)}</em></div>
      ))}
      <p className="hint">금리가 {dy >= 0 ? "+" : ""}{dy}%p 움직일 때 만기별 채권 값 변화 (표면금리 3%, 지금 금리 3%)</p>
    </div>
  );
}

function Example() {
  const [years, setYears] = useState(10);
  const [dy, setDy] = useState(1);
  const d = useBondCalc(0.03, 0.03, years, dy / 100);
  return (
    <>
      <Knob label="남은 기간" value={years} onChange={setYears} min={1} max={30} step={1} unit="년" />
      <Knob label="금리 변화" value={dy} onChange={setDy} min={-3} max={3} step={0.5} unit="%p" />
      {d && <>
        <div className="lp-split">
          <div><span>듀레이션</span><b>{d.modified.toFixed(2)}</b></div>
          <div><span>어림 (-듀레이션 x 금리 변화)</span><b>{(d.approx * 100).toFixed(2)}%</b></div>
          <div><span>정확한 값</span><b>{(d.exact * 100).toFixed(2)}%</b></div>
        </div>
        <p className="hint">듀레이션 {d.modified.toFixed(1)} 이면 금리 1%p 에 값이 약 {d.modified.toFixed(1)}% 움직임. 금리 변화가 클수록 어림과 실제가 벌어지는데, 이 차이(볼록성) 덕분에 금리가 내릴 때 더 벌고 오를 때 덜 잃음</p>
      </>}
    </>
  );
}

export default function Duration() {
  const [dy, setDy] = useState(1);
  return (
    <LearnPage
      id="duration"
      one="듀레이션은 금리가 1%p 움직일 때 채권 값이 몇 % 움직이는지 나타낸 숫자. 대략 남은 만기와 비슷하고, 클수록 더 크게 흔들림"
      figure={<><Bars dy={dy} /><Knob label="금리 변화" value={dy} onChange={setDy} min={-2} max={2} step={0.5} unit="%p" /></>}
      mine={<p>채권 ETF 설명서에는 보통 듀레이션이 적혀 있음. 듀레이션 17 인 장기채 ETF 는 금리가 1%p 오르면 약 17% 빠질 수 있고, 듀레이션 2 인 단기채 ETF 는 약 2%</p>}
      example={<Example />}
      traps={[
        <><b>듀레이션은 어림.</b> 금리가 크게 움직이면 실제 값 변화와 차이가 남. 위 계산의 '어림'과 '정확한 값'을 비교</>,
        <><b>짧을수록 안전하지만 이자도 적은 편.</b> 단기채는 덜 흔들리는 대신 금리가 내릴 때 얻는 몫도 작음</>,
        <>듀레이션은 시간이 지나며 줄어듦. 개별 채권은 만기가 다가오며, ETF 는 담은 채권을 바꾸며 수준을 유지함</>,
      ]}
      sources={[{ name: "laughtale 계산 (맥컬리, 수정 듀레이션, 볼록성 표준식)" }]}
      asof="2026-12-18"
    />
  );
}
