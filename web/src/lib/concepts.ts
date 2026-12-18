/** 배우기 개념 목록. 순서는 화면 순서. related: 오늘의 거시경제에서 그 지표가 크게 움직이면 연결할 지표 키 */
export type ConceptId = string;
export type Concept = { id: ConceptId; group: string; title: string; one: string; related?: string[] };

export const CONCEPTS: Concept[] = [
  { id: "krx-gold", group: "금", title: "KRX 금현물", one: "한국거래소에서 금을 1g 단위로 사고파는 방법", related: ["gold"] },
];

export const GROUPS = [...new Set(CONCEPTS.map((c) => c.group))];
