import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LearnPage } from "../../components/LearnPage";
import { api } from "../../lib/api";
import type { LevRule } from "../../lib/levdata";

function Rules() {
  const [items, setItems] = useState<LevRule[] | null>(null);
  useEffect(() => { api<{ items: LevRule[] }>("/public/leverage/rules").then((r) => setItems(r.items), () => setItems([])); }, []);
  if (!items) return <div className="skel" style={{ height: 300 }} />;
  return (
    <div className="table-wrap">
      <table className="lp-table lev-rules">
        <tbody>{items.map((r) => (
          <tr key={r.key}><td><b>{r.title}</b>{r.verified !== "official" && <> <em className="rb-pending">확인 중</em></>}<small className="gold-note">{r.body}</small></td>
            <td><a href={r.source.url} target="_blank" rel="noreferrer">{r.source.name}</a></td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}

export default function LeverageRules() {
  return (
    <LearnPage
      id="leverage-rules"
      one="국내에서 레버리지 ETF, ETN 을 사려면 사전교육을 듣고 기본예탁금을 넣어 둬야 함. 한 종목만 따라가는 상품은 더 엄격하고, IRP 에서는 아예 살 수 없음"
      figure={<Rules />}
      mine={<p>사회초년생이 매달 적립하는 계좌(연금저축, ISA, IRP)는 레버리지와 거리가 멂. IRP 는 법으로 막혀 있고, 처음 레버리지를 사려면 1천만원 이상이 계좌에 있어야 함. 적립 계획과는 따로 생각하기 (<Link to="/plan">적립 계획</Link>)</p>}
      example={<p>예: 레버리지 ETF 를 처음 사려는 사람은 금융투자교육원에서 1시간 교육을 듣고, 증권 계좌에 1천만원 이상을 둔 뒤 주문할 수 있음. 한 종목을 따라가는 2배 상품이라면 현금 3천만원이 넘어야 하고 모의거래도 마쳐야 함</p>}
      traps={[
        <><b>규제는 자주 바뀜.</b> 2025~2026년에만 해외 상품 교육 의무, 단일종목 기준 강화가 이어졌음. 주문 전 증권사 앱 안내로 다시 확인</>,
        <><b>해외 상장 상품도 대상.</b> 해외 상장 레버리지 ETF 도 국내 증권사로 사려면 같은 교육이 필요</>,
        <>이 화면은 규제 안내이며 레버리지 상품 투자를 권하지 않음</>,
      ]}
      sources={[{ name: "금융위원회 보도자료 (2026-05-15, 07-16, 07-24, 08-28)", url: "https://www.fsc.go.kr" }, { name: "금융투자교육원", url: "https://www.kifin.or.kr" }, { name: "퇴직연금감독규정 제9조", url: "https://www.law.go.kr/행정규칙/퇴직연금감독규정" }]}
      asof="2026-12-18"
    />
  );
}
