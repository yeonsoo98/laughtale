/** 배우기 개념 목록. 순서는 화면 순서. related: 오늘의 거시경제에서 그 지표가 크게 움직이면 연결할 지표 키 */
export type ConceptId = string;
export type Concept = { id: ConceptId; group: string; title: string; one: string; related?: string[] };

export const CONCEPTS: Concept[] = [
  { id: "krx-gold", group: "금", title: "KRX 금현물", one: "한국거래소에서 금을 1g 단위로 사고파는 방법", related: ["gold"] },
  { id: "fx-effect", group: "환율", title: "환율과 해외 투자 수익", one: "해외 주식의 원화 수익은 주가 몫과 환율 몫으로 나뉨", related: ["usdkrw"] },
  { id: "fx-hedge", group: "환율", title: "환노출과 환헤지(H)", one: "같은 미국 주식 ETF 도 이름 끝 (H) 하나로 결과가 달라짐", related: ["usdkrw"] },
  { id: "kimchi-premium", group: "환율", title: "김치프리미엄", one: "같은 비트코인, 금이 국내에서 몇 % 비싸게 거래되는지", related: ["usdkrw", "gold"] },
  { id: "bond-basics", group: "채권", title: "채권이란", one: "나라나 회사에 돈을 빌려주고 정해진 이자와 원금을 받는 증서", related: ["ktb10y", "ust10y"] },
  { id: "bond-price", group: "채권", title: "금리와 채권 가격", one: "금리가 오르면 이미 있는 채권 값은 내려감", related: ["ust10y", "ktb10y"] },
  { id: "duration", group: "채권", title: "듀레이션", one: "금리가 1%p 움직일 때 채권 값이 몇 % 움직이는지", related: ["ust10y"] },
  { id: "bond-etf", group: "채권", title: "채권 ETF 고르기", one: "만기가 길수록 더 크게 흔들림: 2022년 장기채 -31%", related: ["ust10y"] },
  { id: "rates-read", group: "채권", title: "국채 금리 읽기", one: "3년, 10년 국채 금리가 뜻하는 것과 보는 곳", related: ["ktb10y", "ust10y", "ust2y"] },
  { id: "irp-bond", group: "채권", title: "IRP 70% 규칙과 채권", one: "IRP 는 위험자산을 70%까지, 나머지 30%는 안전자산으로", related: [] },
  { id: "us-rates", group: "미국 금리", title: "미국 금리 3개월, 2년, 10년", one: "만기마다 다른 미국 국채 금리가 무엇을 반영하는지", related: ["ust2y", "ust10y"] },
  { id: "yield-spread", group: "미국 금리", title: "장단기 금리차와 역전", one: "10년 금리가 2년 금리보다 낮아지는 일과 경기침체의 관계", related: ["spread"] },
  { id: "leverage-etf", group: "레버리지", title: "레버리지 ETF란", one: "하루 수익률의 2배, 3배를 따라가는 ETF", related: ["ndx"] },
  { id: "vol-drag", group: "레버리지", title: "변동성 끌림", one: "오르내림만 반복해도 레버리지는 줄어드는 이유", related: ["ndx"] },
  { id: "leverage-history", group: "레버리지", title: "실제 역사로 본 3배", one: "닷컴 붕괴, 금융위기, 2022년에 3배는 어떻게 됐나", related: ["ndx"] },
  { id: "inverse-etf", group: "레버리지", title: "인버스 ETF", one: "떨어지면 버는 ETF 도 오래 들고 있으면 어긋남", related: ["ndx"] },
  { id: "leverage-rules", group: "레버리지", title: "국내 레버리지 규제", one: "사전교육, 기본예탁금, 연금 계좌 제한", related: [] },
];

export const GROUPS = [...new Set(CONCEPTS.map((c) => c.group))];
