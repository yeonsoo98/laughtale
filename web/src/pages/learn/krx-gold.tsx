import { Link } from "react-router-dom";
import { GoldCompare } from "../../components/GoldCompare";
import { LearnPage } from "../../components/LearnPage";

/** 증권사 → KRX 금시장 → 예탁결제원 보관, 꺼낼 때만 부가세 */
function Flow() {
  const box = (x: number, label: string, sub: string, fill = "#fff") => (
    <g transform={`translate(${x},20)`}>
      <rect width="150" height="74" rx="14" fill={fill} stroke="#d5d9df" />
      <text x="75" y="33" textAnchor="middle" fontSize="15" fontWeight="650" fill="#12161b">{label}</text>
      <text x="75" y="55" textAnchor="middle" fontSize="12.5" fill="#6a7380">{sub}</text>
    </g>
  );
  const arrow = (x: number) => <path d={`M${x} 57h34m-7-6 7 6-7 6`} stroke="#0a6b4f" strokeWidth="2" fill="none" />;
  return (
    <svg className="lp-fig" viewBox="0 0 560 170" role="img" aria-label="증권사 앱에서 주문하면 한국거래소 금시장에서 거래되고 금은 예탁결제원에 보관됨. 팔 때는 세금이 없고 실물로 꺼낼 때만 부가세 10%">
      {box(0, "증권사 앱", "1g 단위 주문")}{arrow(156)}
      {box(205, "KRX 금시장", "부가세 면제", "#e4f2ec")}{arrow(361)}
      {box(410, "예탁결제원", "금 보관")}
      <path d="M485 100v26" stroke="#e0393e" strokeWidth="2" strokeDasharray="4 4" />
      <text x="485" y="148" textAnchor="middle" fontSize="13" fill="#b3261e">실물로 꺼내면 부가세 10%</text>
      <text x="280" y="148" textAnchor="middle" fontSize="13" fill="#085540">팔아서 남은 이익: 세금 없음</text>
    </svg>
  );
}

export default function KrxGold() {
  return (
    <LearnPage
      id="krx-gold"
      one="금을 은행이나 금은방이 아니라 한국거래소 시장에서 1g 단위로 사고파는 방법. 산 금은 예탁결제원이 보관해 줌"
      figure={<Flow />}
      mine={<>
        <p>적립 계획에서 금을 조금 담기로 했다면, 어느 계좌에서 사느냐에 따라 세금이 다름. 일반 계좌라면 KRX 금현물은 판 이익에 세금이 없고, 금 ETF는 이익의 15.4%</p>
        <p>반대로 ISA나 연금저축 안에서는 금 ETF만 살 수 있음. 내 계좌 구성은 <Link to="/portfolio">계좌, 거래</Link>에서 'KRX 금현물' 종류로 만들면 g 단위로 기록됨</p>
      </>}
      example={<GoldCompare compact />}
      traps={[
        <><b>실물로 꺼내면 10% 세금.</b> 시장 안에서 사고팔 때는 부가세가 없지만, 골드바로 꺼내는 순간 내가 산 값(평균 단가 x 수량)의 10%를 부가세로 냄. 꺼낼 수 있는 단위도 100g, 1kg으로 정해져 있고 개당 2만원 안팎 수수료가 붙음</>,
        <><b>ISA, 연금 계좌에는 못 넣음.</b> 법에 정한 ISA, 연금 계좌의 운용 자산 목록에 금 실물이 없고, KRX 금현물은 따로 만든 금현물 계좌에서만 거래됨. 절세 계좌 안에서 금을 담고 싶다면 금 ETF로</>,
        <><b>다른 증권사로 옮기기 어려움 (확인 중).</b> 증권사를 바꾸려면 팔고 다시 사야 한다는 안내가 많지만 공식 문서로는 아직 확인 못 함. 다시 사면 수수료가 또 듦</>,
        <>수수료는 증권사마다 다르고, 사고팔 때마다 붙으므로 자주 사고팔수록 불리함. 금은 이자나 배당이 없어 오랫동안 제자리인 때도 있었음</>,
      ]}
      sources={[
        { name: "KRX 금시장 리플릿", url: "https://open.krx.co.kr/contents/OPN/01/01050204/KRX_GOLD_Leaflet_20231226.pdf" },
        { name: "조세특례제한법 제126조의7", url: "https://www.law.go.kr/법령/조세특례제한법/제126조의7" },
        { name: "같은 법 시행령 제121조의7", url: "https://www.law.go.kr/법령/조세특례제한법시행령/제121조의7" },
        { name: "같은 법 제91조의18 (ISA)", url: "https://www.law.go.kr/법령/조세특례제한법/제91조의18" },
      ]}
      asof="2026-12-18"
      pending={["다른 증권사로 이전 불가", "수수료, 보관료 금액"]}
    />
  );
}
