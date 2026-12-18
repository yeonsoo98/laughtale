import { useState } from "react";
import { Knob, LearnPage } from "../../components/LearnPage";
import { SeriesChart } from "../../components/SeriesChart";
import { pct0, useZig } from "../../lib/levdata";

/** 하루 +move, 다음 날 -move 반복할 때 지수와 3배의 가치 (그림용 선, 숫자 결과는 서버 계산) */
function path(days: number, move: number, lev: number) {
  let v = 1; const out = [{ date: day(0), value: 1 }];
  for (let i = 0; i < days; i++) { v *= 1 + lev * (i % 2 === 0 ? move : -move); out.push({ date: day(i + 1), value: v }); }
  return out;
}
function day(i: number) { return new Date(Date.UTC(2026, 0, 1) + i * 864e5).toISOString().slice(0, 10); }

function Example() {
  const [days, setDays] = useState(100);
  const [move, setMove] = useState(3);
  const [lev, setLev] = useState(3);
  const z = useZig(days, move / 100, lev);
  return (
    <>
      <Knob label="날 수" value={days} onChange={setDays} min={10} max={250} step={10} unit="일" />
      <Knob label="하루 오르내림" value={move} onChange={setMove} min={1} max={8} step={0.5} unit="%" />
      <Knob label="배수" value={lev} onChange={setLev} min={1} max={3} step={1} unit="배" />
      {z && <div className="lp-split">
        <div><span>지수</span><b className={z.index < 0 ? "down" : ""}>{pct0(z.index)}</b></div>
        <div><span>기대 (지수 x {lev})</span><b className={z.naive < 0 ? "down" : ""}>{pct0(z.naive)}</b></div>
        <div><span>실제 {lev}배</span><b className={z.leveraged < 0 ? "down" : ""}>{pct0(z.leveraged)}</b></div>
      </div>}
    </>
  );
}

export default function VolDrag() {
  return (
    <LearnPage
      id="vol-drag"
      one="지수가 오르내림만 반복해 제자리에 가까워도, 레버리지 ETF 는 매일 복리로 계산되는 탓에 조금씩 줄어듦. 흔들림이 클수록, 배수가 클수록, 오래 들수록 더 줄어듦"
      figure={<>
        <SeriesChart label="하루 +3%, -3% 를 100일 반복할 때" fmt={(v) => `${Math.round(v * 100)}`} height={220}
          lines={[{ name: "지수", color: "#9aa2ad", points: path(100, 0.03, 1) }, { name: "3배", color: "#0a6b4f", points: path(100, 0.03, 3) }]} />
        <p className="hint">100에서 시작. 지수는 -4% 인데 3배는 -33%</p>
      </>}
      mine={<p>'지수가 결국 오를 테니 3배로 오래 들고 있겠다'는 생각이 위험한 이유. 지수가 제자리로 돌아와도 3배 ETF 는 크게 잃은 채일 수 있음. 실제 역사에서 어땠는지는 '실제 역사로 본 3배'</p>}
      example={<Example />}
      traps={[
        <><b>계속 오르기만 하면 오히려 더 벌기도 함.</b> 흔들림 없이 꾸준히 오른 시기에는 지수 x 3 보다 많이 오름. 문제는 그런 시기를 미리 알 수 없다는 것</>,
        <><b>흔들림이 큰 시장일수록 손해.</b> 하루 오르내림이 2배가 되면 끌림은 약 4배로 커짐</>,
        <>이 예시는 비용을 뺀 계산. 실제로는 보수와 빌린 돈 이자가 더 빠짐</>,
      ]}
      sources={[{ name: "laughtale 계산 (매일 복리)" }]}
      asof="2026-12-18"
    />
  );
}
