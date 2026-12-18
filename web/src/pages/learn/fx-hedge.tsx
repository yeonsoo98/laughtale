import { useState } from "react";
import { Knob, LearnPage } from "../../components/LearnPage";
import { pctS, tone, useHedge } from "../../lib/fxdata";

/** 환노출(원화 수익률)과 환헤지에 가까운 값(달러 수익률)을 기간별로 */
function Table() {
  const { d, error } = useHedge();
  if (error) return <div className="error">{error}</div>;
  if (!d) return <div className="skel" style={{ height: 200 }} />;
  return (
    <>
      <div className="table-wrap">
        <table className="lp-table">
          <thead><tr><th>기간</th><th>환노출 (원화)</th><th>환헤지에 가까움 (달러)</th><th>차이 = 환율 몫</th></tr></thead>
          <tbody>{d.rows.map((r) => (
            <tr key={r.years}><td>최근 {r.years}년</td><td className={tone(r.krw)}>{pctS(r.krw, 0)}</td><td className={tone(r.usd)}>{pctS(r.usd, 0)}</td><td className={tone(r.fx)}>{pctS(r.fx, 0)}</td></tr>
          ))}</tbody>
        </table>
      </div>
      <p className="hint">{d.name}, 배당 다시 투자, {d.asof} 기준. 실제 환헤지 상품은 여기서 헤지 비용(두 나라 금리 차)과 보수를 더 뺌</p>
    </>
  );
}

function Example() {
  const [r, setR] = useState(10);
  const [f, setF] = useState(-5);
  const [cost, setCost] = useState(1.5);
  const open = ((1 + r / 100) * (1 + f / 100) - 1) * 100, hedged = r - cost;
  return (
    <>
      <Knob label="미국 주가 변화 (달러 기준, 1년)" value={r} onChange={setR} min={-40} max={60} step={5} unit="%" />
      <Knob label="같은 기간 환율 변화" value={f} onChange={setF} min={-20} max={20} step={1} unit="%" />
      <Knob label="1년 헤지 비용 (가정)" value={cost} onChange={setCost} min={-1} max={4} step={0.5} unit="%" />
      <div className="lp-split">
        <div><span>환노출</span><b className={tone(open)}>{pctS(open / 100)}</b></div>
        <div><span>환헤지 (H)</span><b className={tone(hedged)}>{pctS(hedged / 100)}</b></div>
        <div><span>유리한 쪽</span><b>{Math.abs(open - hedged) < 0.05 ? "같음" : open > hedged ? "환노출" : "환헤지"}</b></div>
      </div>
      <p className="hint">환노출 = (1 + 주가 변화) x (1 + 환율 변화) - 1. 환헤지 ≈ 주가 변화 - 헤지 비용. 헤지 비용은 대략 미국 금리 - 한국 금리 (미국 금리가 높으면 비용, 낮으면 오히려 이득)</p>
    </>
  );
}

function Diagram() {
  return (
    <svg className="lp-fig" viewBox="0 0 560 150" role="img" aria-label="환노출 상품은 미국 주가와 환율 변화를 모두 받고, 환헤지 상품은 환율 변화를 선물환 계약으로 거의 지움">
      <text x="0" y="22" fontSize="14" fontWeight="650" fill="#12161b">환노출</text>
      <rect x="90" y="8" width="160" height="26" rx="8" fill="#e4f2ec" /><text x="170" y="26" textAnchor="middle" fontSize="13" fill="#085540">미국 주가 변화</text>
      <text x="262" y="26" fontSize="16" fill="#6a7380">+</text>
      <rect x="280" y="8" width="140" height="26" rx="8" fill="#fff" stroke="#d5d9df" /><text x="350" y="26" textAnchor="middle" fontSize="13" fill="#39424e">환율 변화</text>
      <text x="0" y="82" fontSize="14" fontWeight="650" fill="#12161b">환헤지 (H)</text>
      <rect x="90" y="68" width="160" height="26" rx="8" fill="#e4f2ec" /><text x="170" y="86" textAnchor="middle" fontSize="13" fill="#085540">미국 주가 변화</text>
      <text x="262" y="86" fontSize="16" fill="#6a7380">-</text>
      <rect x="280" y="68" width="140" height="26" rx="8" fill="#fff" stroke="#d5d9df" strokeDasharray="4 3" /><text x="350" y="86" textAnchor="middle" fontSize="13" fill="#39424e">헤지 비용</text>
      <text x="0" y="132" fontSize="12.5" fill="#6a7380">환헤지 상품은 달러를 미리 정한 값에 되파는 계약(선물환)으로 환율 변화를 거의 지움</text>
    </svg>
  );
}

export default function FxHedge() {
  return (
    <LearnPage
      id="fx-hedge"
      one="국내에 상장된 미국 주식 ETF 는 두 종류: 환율 변화를 그대로 받는 환노출, 이름 끝에 (H)가 붙어 환율 영향을 거의 지운 환헤지"
      figure={<Diagram />}
      mine={<>
        <p>연금저축, ISA 에서 미국 주식 ETF 를 고를 때 같은 지수라도 (H) 여부로 결과가 달라짐. 아래 표는 같은 미국 대표 ETF 를 원화로 볼 때와 달러로 볼 때의 실제 차이</p>
        <Table />
      </>}
      example={<Example />}
      traps={[
        <><b>헤지에도 비용이 듦.</b> 미국 금리가 한국보다 높으면 1년에 그 차이만큼 덜 남음. 환율이 그대로여도 생기는 비용</>,
        <><b>무엇이 낫다고 정할 수 없음.</b> 원화가 약해지는 시기에는 환노출이, 강해지는 시기에는 환헤지가 유리했음. 앞으로의 환율은 아무도 모름</>,
        <>2008년, 2020년처럼 주가가 크게 빠질 때 환율이 함께 오른(원화 약세) 적이 많아, 환노출 상품은 원화 기준 하락 폭이 줄기도 했음. 늘 그렇다는 보장은 없음</>,
        <>환헤지는 완벽하지 않음. 계약을 맞추는 주기와 보수 때문에 달러 수익률과 조금씩 차이 남</>,
      ]}
      sources={[{ name: "Yahoo Finance 시세 (개인 확인용)" }, { name: "한국은행 ECOS 매매기준율", url: "https://ecos.bok.or.kr" }]}
      asof="오늘"
    />
  );
}
