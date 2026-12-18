import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Knob, LearnPage } from "../../components/LearnPage";
import { SeriesChart } from "../../components/SeriesChart";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { pctS, tone } from "../../lib/fxdata";

type Row = { date: string; premium: number; krw: number; usd: number; fx: number };
type Pair = { key: string; name: string; when: string; sources: string; rows: Row[]; unavailable: string | null;
  summary: { last: Row; avg: number; min: number; max: number; days: number } | null };
type Out = { pairs: Pair[]; note: string };

/** 최근 1년 프리미엄 (로그인한 사람만: 개인 확인용 출처) */
function Recent() {
  const { user } = useAuth();
  const [d, setD] = useState<Out | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { if (user) api<Out>("/macro/premium").then(setD, (e) => setError(e.message)); }, [user]);
  if (!user) return <p className="muted">최근 1년 비트코인, 이더리움, 금의 실제 프리미엄은 <Link to="/login">로그인</Link>하면 보임 (개인 확인용 시세라 공개 화면에는 싣지 않음)</p>;
  if (error) return <div className="error">{error}</div>;
  if (!d) return <div className="skel" style={{ height: 260 }} />;
  const ok = d.pairs.filter((p) => p.rows.length);
  const colors: Record<string, string> = { BTC: "#0a6b4f", ETH: "#9aa2ad", GOLD: "#b08a2e" };
  return (
    <>
      {ok.length > 0 && <SeriesChart label="최근 1년 김치프리미엄" zero fmt={(v) => `${(v * 100).toFixed(1)}%`}
        lines={ok.map((p) => ({ name: p.name, color: colors[p.key] ?? "#39424e", points: p.rows.map((r) => ({ date: r.date, value: r.premium })) }))} />}
      <div className="table-wrap">
        <table className="lp-table kp-table">
          <thead><tr><th>무엇</th><th>최근</th><th>1년 평균</th><th>1년 범위</th></tr></thead>
          <tbody>{d.pairs.map((p) => p.summary ? (
            <tr key={p.key}><td>{p.name}<small className="gold-note">{p.when}, {p.summary.last.date}</small></td>
              <td className={tone(p.summary.last.premium)}><b>{pctS(p.summary.last.premium, 2)}</b></td><td>{pctS(p.summary.avg, 2)}</td>
              <td className="nowrap">{pctS(p.summary.min, 1)} ~ {pctS(p.summary.max, 1)}</td></tr>
          ) : (
            <tr key={p.key}><td>{p.name}</td><td colSpan={3} className="muted" style={{ textAlign: "left" }}>{p.unavailable ?? "값 없음"}</td></tr>
          ))}</tbody>
        </table>
      </div>
      <p className="hint">{d.note}. 출처: {[...new Set(d.pairs.map((p) => p.sources))].join(" / ")}</p>
    </>
  );
}

function Example() {
  const [krw, setKrw] = useState(140);
  const [usd, setUsd] = useState(100);
  const [fx, setFx] = useState(1350);
  const p = krw * 1_000_000 / (usd * 1000 * fx) - 1;
  return (
    <>
      <Knob label="국내 거래소 비트코인 1개" value={krw} onChange={setKrw} min={100} max={200} step={1} unit="백만원" />
      <Knob label="해외 거래소 비트코인 1개" value={usd} onChange={setUsd} min={60} max={150} step={1} unit="천 달러" />
      <Knob label="원/달러 환율" value={fx} onChange={setFx} min={1100} max={1600} step={10} unit="원" />
      <div className="lp-split">
        <div><span>해외 값을 원화로</span><b>{(usd * 1000 * fx / 1_000_000).toFixed(1)}백만원</b></div>
        <div><span>국내 값</span><b>{krw}백만원</b></div>
        <div><span>프리미엄</span><b className={tone(p)}>{pctS(p, 2)}</b></div>
      </div>
      <p className="hint">프리미엄 = 국내 원화 가격 / (해외 달러 가격 x 환율) - 1. 금은 단위를 맞춤 (해외 1온스 = 31.1035g)</p>
    </>
  );
}

export default function KimchiPremium() {
  return (
    <LearnPage
      id="kimchi-premium"
      one="같은 비트코인이나 금이 국내 시장에서 해외보다 몇 % 비싸게(또는 싸게) 거래되는지를 나타낸 숫자"
      figure={<Recent />}
      mine={<>
        <p>프리미엄이 높을 때 국내에서 사면 해외보다 비싸게 사는 셈이고, 나중에 프리미엄이 줄면 가격이 그대로여도 그만큼 손해. 반대로 마이너스(역프리미엄)일 때도 있음</p>
        <p>금도 같음: KRX 금 가격이 국제 금값을 원화로 바꾼 값보다 높으면 프리미엄. <Link to="/learn/krx-gold">KRX 금현물</Link> 참고</p>
      </>}
      example={<Example />}
      traps={[
        <><b>시각이 다르면 가짜 프리미엄.</b> 국내 오전 9시 값과 해외 밤 값을 비교하면 그사이 움직임이 프리미엄처럼 보임. 여기서는 세 값(국내, 해외, 환율)을 같은 시각으로 맞춤</>,
        <><b>차이가 바로 사라지지 않음.</b> 해외로 돈과 코인을 옮기는 데 절차, 한도, 시간, 수수료가 있어 국내와 해외 가격 차이가 오래 남기도 함</>,
        <>환율을 무엇으로 쓰느냐(은행 고시 매매기준율, 실시간 환율)에 따라 값이 조금씩 달라짐. 작은 차이는 크게 의미 두지 않기</>,
      ]}
      sources={[{ name: "업비트, Coinbase, Yahoo 시세 (개인 확인용, 공개 전 교체 예정)" }, { name: "공공데이터포털 금융위원회 일반상품시세 (KRX 금)", url: "https://www.data.go.kr" }]}
      asof="오늘"
    />
  );
}
