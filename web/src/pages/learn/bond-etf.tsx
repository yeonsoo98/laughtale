import { Link } from "react-router-dom";
import { LearnPage } from "../../components/LearnPage";
import { useBondEtfs } from "../../lib/bonddata";
import { pctS, tone } from "../../lib/fxdata";

function Table() {
  const { d, error } = useBondEtfs();
  if (error) return <div className="error">{error}</div>;
  if (!d) return <div className="skel" style={{ height: 300 }} />;
  const keys = Object.keys(d.names);
  return (
    <>
      <div className="table-wrap">
        <table className="lp-table">
          <thead><tr><th>해</th>{keys.map((k) => <th key={k}>{d.names[k].replace("미 ", "").replace(/ \(.+\)/, "")}<small className="gold-note">{k}</small></th>)}</tr></thead>
          <tbody>{d.rows.map((r) => (
            <tr key={r.year} className={r.year === 2022 ? "on" : undefined}><td>{r.year}{r.year === d.partial_year && <small className="gold-note">{d.asof}까지</small>}</td>
              {keys.map((k) => { const v = r[k]; return <td key={k} className={v == null ? "" : tone(v)}>{v == null ? "-" : pctS(v)}</td>; })}</tr>
          ))}</tbody>
        </table>
      </div>
      <p className="hint">달러 기준, 이자 다시 투자, 실제 시세 (Yahoo, 개인 확인용). 2022년은 미국 금리가 빠르게 오른 해</p>
    </>
  );
}

export default function BondEtf() {
  return (
    <LearnPage
      id="bond-etf"
      one="채권 ETF 는 만기에 따라 성격이 다름: 단기채는 예금처럼 덜 흔들리고, 장기채는 주식만큼 흔들리기도 함"
      figure={<Table />}
      mine={<>
        <p>연금 계좌에서 '안전하게' 채권 ETF 를 고를 때, 이름의 만기(단기, 3년, 10년, 30년)와 듀레이션을 먼저 보기. 같은 국채라도 장기는 2022년에 30% 넘게 빠졌음</p>
        <p>국내 상장 미국 채권 ETF 는 환율도 함께 받음. (H) 가 붙으면 환율 영향을 거의 지움 (<Link to="/learn/fx-hedge">환노출과 환헤지</Link>)</p>
      </>}
      example={<p>표에서 한 해만 골라 보기: 2020년(금리가 내린 해) 장기채는 +18%, 2022년(금리가 오른 해) -31%. 같은 '국채'여도 만기에 따라 결과가 이렇게 다름. 만기별로 금리 1%p 에 얼마나 움직이는지는 <Link to="/learn/duration">듀레이션</Link>에서 직접 바꿔 볼 수 있음</p>}
      traps={[
        <><b>'채권 = 안전'이 아님.</b> 장기채 ETF 는 금리가 오를 때 주식만큼 떨어지기도 함. 안전한 몫으로 담으려면 단기채나 예금성 상품이 더 맞음</>,
        <><b>과거 수익률은 금리 흐름 덕.</b> 2010년대 장기채 성과는 금리가 내려간 시기 덕분. 지금 금리 수준에서 같은 일이 반복된다는 보장 없음</>,
        <>국내 채권 ETF 와 해외 채권 ETF 는 세금이 다를 수 있음. 일반 계좌에서는 이자와 매매차익이 배당소득으로 과세되는 경우가 많아 연금, ISA 안에서 담는 경우가 많음</>,
      ]}
      sources={[{ name: "Yahoo Finance 시세 (개인 확인용)" }]}
      asof="오늘"
    />
  );
}
