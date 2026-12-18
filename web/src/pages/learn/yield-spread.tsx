import { useEffect, useState } from "react";
import { Knob, LearnPage } from "../../components/LearnPage";
import { SeriesChart } from "../../components/SeriesChart";
import { api } from "../../lib/api";

type Inv = { start: string; end: string; days: number; low: number; months_to_recession: number | null };
type Spread = { points: { date: string; value: number }[]; last: { date: string; value: number; long: number; short: number };
  inversions: Inv[]; recessions: { from: string; to: string }[]; recessions_checked: boolean; recessions_source: string; source: string };

function useSpread() {
  const [d, setD] = useState<Spread | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Spread>("/public/rates/spread").then(setD, (e) => setError(e.message)); }, []);
  return { d, error };
}

function Figure({ d }: { d: Spread }) {
  return (
    <>
      <SeriesChart label="미국 10년 - 2년 금리차" zero fmt={(v) => `${v.toFixed(1)}%p`} height={260}
        shades={d.recessions} lines={[{ name: "10년 - 2년", color: "#0a6b4f", points: d.points }]} />
      <p className="hint">회색 띠: 미국 경기침체 기간 (NBER){!d.recessions_checked && " (확인 중)"}. 선이 0 아래면 역전</p>
    </>
  );
}

function Inversions({ d }: { d: Spread }) {
  return (
    <div className="table-wrap">
      <table className="lp-table">
        <thead><tr><th>역전 시작</th><th>이어진 기간</th><th>가장 깊었을 때</th><th>침체까지</th></tr></thead>
        <tbody>{d.inversions.map((i) => (
          <tr key={i.start}><td>{i.start.slice(0, 7)}</td><td>{Math.round(i.days / 21)}개월쯤</td><td className="down">{i.low.toFixed(2)}%p</td>
            <td>{i.months_to_recession === null ? "아직 없음" : i.months_to_recession === 0 ? "침체 중 시작" : `${i.months_to_recession}개월`}</td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function Example() {
  const [short, setShort] = useState(4.5);
  const [long, setLong] = useState(4.2);
  const s = long - short;
  return (
    <>
      <Knob label="2년 금리" value={short} onChange={setShort} min={0} max={8} step={0.05} unit="%" />
      <Knob label="10년 금리" value={long} onChange={setLong} min={0} max={8} step={0.05} unit="%" />
      <div className="lp-split">
        <div><span>금리차 (10년 - 2년)</span><b className={s < 0 ? "down" : ""}>{s > 0 ? "+" : ""}{s.toFixed(2)}%p</b></div>
        <div><span>상태</span><b>{s < 0 ? "역전" : s < 0.25 ? "거의 평평" : "정상 (오른쪽 위로)"}</b></div>
        <div><span>뜻</span><b style={{ fontSize: 14 }}>{s < 0 ? "앞으로 금리가 내려갈 거란 예상" : "긴 돈에 이자를 더 받음"}</b></div>
      </div>
    </>
  );
}

export default function YieldSpread() {
  const { d, error } = useSpread();
  return (
    <LearnPage
      id="yield-spread"
      one="보통 오래 빌려줄수록 이자를 더 받아 10년 금리가 2년보다 높음. 이게 뒤집히는 '역전'은 사람들이 앞으로 경기가 나빠져 금리가 내려갈 거라 본다는 신호로 읽힘"
      figure={error ? <div className="error">{error}</div> : d ? <Figure d={d} /> : <div className="skel" style={{ height: 260 }} />}
      mine={d ? <>
        <p>지금({d.last.date}) 미국 10년 {d.last.long.toFixed(2)}%, 2년 {d.last.short.toFixed(2)}%, 금리차 <b>{d.last.value > 0 ? "+" : ""}{d.last.value.toFixed(2)}%p</b>{d.last.value < 0 ? ": 역전 상태" : ""}</p>
        <p>지난 역전과 그 뒤 경기침체까지 걸린 시간. 역전 뒤 침체가 왔던 적이 많지만, 걸린 시간이 몇 달에서 2년 가까이까지 제각각</p>
        <Inversions d={d} />
      </> : null}
      example={<Example />}
      traps={[
        <><b>시점을 맞히는 도구가 아님.</b> 역전부터 침체까지 수개월에서 2년 가까이 걸렸고, 그사이 주가가 오른 때도 많았음</>,
        <><b>늘 맞지는 않음.</b> 2022년부터 2024년까지 이어진 역전 뒤에는 이 자료 기준 아직 경기침체가 없음</>,
        <>2년 대신 3개월 금리로 재는 방법도 있어, 어떤 금리차를 썼는지에 따라 역전 시점이 조금 다름</>,
      ]}
      sources={[{ name: "연준 H.15 (미국 국채 2년, 10년)", url: "https://www.federalreserve.gov/releases/h15/" }, { name: "NBER 미국 경기순환 기준일", url: d?.recessions_source }]}
      asof={d?.last.date ?? "오늘"}
      pending={d && !d.recessions_checked ? ["경기침체 기간 날짜 (NBER 원문 확인 전)"] : undefined}
    />
  );
}
