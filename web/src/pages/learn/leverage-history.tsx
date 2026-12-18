import { useState } from "react";
import { LearnPage } from "../../components/LearnPage";
import { SeriesChart } from "../../components/SeriesChart";
import { PERIODS, pct0, useSim, type Sim } from "../../lib/levdata";

function Figure({ d }: { d: Sim }) {
  const lines = [
    { name: "나스닥100", color: "#9aa2ad", points: d.index },
    { name: "2배 (계산)", color: "#7fb8a4", points: d.x2 },
    { name: "3배 (계산)", color: "#0a6b4f", points: d.x3 },
    ...(d.actual ? [{ name: "실제 3배 ETF", color: "#12161b", points: d.actual, dash: true }] : []),
  ];
  return <SeriesChart label={`${d.label} 나스닥100과 2배, 3배`} fmt={(v) => `${Math.round(v * 100)}`} lines={lines} height={260} />;
}

function Table({ d }: { d: Sim }) {
  const s = d.summary;
  return (
    <div className="table-wrap">
      <table className="lp-table">
        <thead><tr><th>{d.from} ~ {d.to}</th><th>끝에</th><th>가장 크게 빠졌을 때</th></tr></thead>
        <tbody>
          <tr><td>나스닥100 지수</td><td className={s.index < 0 ? "down" : "up"}>{pct0(s.index)}</td><td className="down">{pct0(s.dd_index)}</td></tr>
          <tr><td>흔한 기대 (지수 x 3)</td><td>{pct0(s.naive3)}</td><td>-</td></tr>
          <tr className="on"><td>3배 (매일 복리, 비용 포함 계산)</td><td className={s.x3 < 0 ? "down" : "up"}>{pct0(s.x3)}</td><td className="down">{pct0(s.dd_x3)}</td></tr>
          {s.actual3 !== null && <tr><td>실제 3배 ETF (TQQQ)</td><td className={s.actual3 < 0 ? "down" : "up"}>{pct0(s.actual3)}</td><td>-</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

export default function LeverageHistory() {
  const [period, setPeriod] = useState("hike");
  const { d, error } = useSim(period);
  return (
    <LearnPage
      id="leverage-history"
      one="나스닥100 지수의 실제 하루 수익률로 3배를 매일 복리로 계산해 보면, 지수가 크게 빠진 시기에는 거의 다 사라졌고 꾸준히 오른 시기에는 지수 x 3 보다 더 오름"
      figure={<>
        <div className="seg" style={{ marginBottom: 10, flexWrap: "wrap" }}>{PERIODS.map(([k, n]) => <button key={k} className={k === period ? "on" : ""} onClick={() => setPeriod(k)}>{n}</button>)}</div>
        {error ? <div className="error">{error}</div> : d ? <Figure d={d} /> : <div className="skel" style={{ height: 260 }} />}
      </>}
      mine={d ? <Table d={d} /> : <div className="skel" style={{ height: 160 }} />}
      example={<p>닷컴 붕괴(2000~2003) 때 지수는 약 -66% 였지만 3배는 -99% 를 넘음. 2022년처럼 지수가 2년 뒤 거의 제자리였던 때도 3배는 30% 넘게 잃은 채였음. 위 버튼으로 구간을 바꿔 확인. 계산이 맞는지는 실제 3배 ETF(2010년 상장) 선과 비교</p>}
      traps={[
        <><b>최근 10년 결과만 보면 착각하기 쉬움.</b> 2010년대 이후 나스닥은 유난히 꾸준히 오른 시기. 3배 ETF 가 생기기 전의 하락기를 함께 봐야 함</>,
        <><b>계산과 실제는 조금 다름.</b> 실제 ETF 는 배당, 스왑 비용, 보수가 달라 계산과 몇 %씩 차이 남</>,
        <>과거 결과이며 앞으로를 뜻하지 않음. 특정 상품을 사거나 팔라는 뜻이 아님</>,
      ]}
      sources={[{ name: d?.sources ?? "나스닥100 지수, 미국 3개월 국채 금리" }, { name: `가정: 1년 보수 ${d ? (d.fee * 100).toFixed(1) : "0.9"}%, 빌린 돈 이자 = 미국 3개월 국채 금리` }]}
      asof={d?.to ?? "오늘"}
    />
  );
}
