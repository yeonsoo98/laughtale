/** 배우기 개념 목록. 순서는 화면 순서. related: 오늘의 거시경제에서 그 지표가 크게 움직이면 연결할 지표 키 */
export type ConceptId = string;
export type Concept = { id: ConceptId; group: string; title: string; one: string; related?: string[] };

export const CONCEPTS: Concept[] = [
  { id: "krx-gold", group: "금", title: "KRX 금현물", one: "한국거래소에서 금을 1g 단위로 사고파는 방법", related: ["gold"] },
  { id: "fx-effect", group: "환율", title: "환율과 해외 투자 수익", one: "해외 주식의 원화 수익은 주가 몫과 환율 몫으로 나뉨", related: ["usdkrw"] },
  { id: "fx-hedge", group: "환율", title: "환노출과 환헤지(H)", one: "같은 미국 주식 ETF 도 이름 끝 (H) 하나로 결과가 달라짐", related: ["usdkrw"] },
  { id: "kimchi-premium", group: "환율", title: "김치프리미엄", one: "같은 비트코인, 금이 국내에서 몇 % 비싸게 거래되는지", related: ["usdkrw", "gold"] },
];

export const GROUPS = [...new Set(CONCEPTS.map((c) => c.group))];
