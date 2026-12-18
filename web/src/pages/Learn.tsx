import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { MacroToday } from "../components/MacroToday";
import { RuleBoard } from "../components/RuleBoard";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { wonCompact as w } from "../poneglyph/format";
import { CONCEPTS, GROUPS } from "../lib/concepts";

type N = {
  year: number; checked: string; pension_limit: number; combined_limit: number; rate_low: number; rate_high: number; salary_line: number; early_rate: number;
  isa_year: number; isa_total: number; isa_years: number; isa_free: number; isa_free_low: number; isa_low_salary: number; isa_rate: number;
  us_free: number; us_rate: number; interest_rate: number; crypto_from: string; sources: { name: string; url: string }[];
};
const pc = (v: number) => `${+(v * 100).toFixed(1)}%`;
type Topic = { id: string; name: string; one: string; good: ReactNode[]; care: ReactNode[]; start: ReactNode };

/** 순서는 돈을 모을 때 챙기는 순서. 세법 숫자는 서버 기준표에서 받음 */
const topics = (n: N): { group: string; items: Topic[] }[] => [
  { group: "어디에 넣을까 (계좌)", items: [
    { id: "emergency", name: "비상금", one: "투자보다 먼저, 몇 달 치 생활비를 통장에",
      good: ["갑자기 돈이 필요할 때 손해 보고 팔지 않아도 됨", "주가가 내려도 적립을 멈추지 않을 수 있음"],
      care: ["언제든 뺄 수 있는 통장에 두고, 많이 쌓아 두기만 하지는 않기"], start: "월급 통장과 다른 통장 하나를 만들어 3~6달 치 생활비부터" },
    { id: "pension", name: "연금저축", one: "넣은 만큼 연말정산 때 세금을 돌려받는 노후 계좌",
      good: [`1년에 ${w(n.pension_limit)}(월 ${w(n.pension_limit / 12)})까지 넣은 돈의 ${pc(n.rate_low)}를 세금에서 빼 줌. 총급여 ${w(n.salary_line)} 초과면 ${pc(n.rate_high)}`, "계좌 안에서 ETF를 사고팔 때는 세금을 바로 떼지 않아 그만큼 더 굴러감"],
      care: ["55세부터 연금으로 받는 돈. 곧 쓸 돈을 넣지 않기", `세금 혜택을 받은 돈과 수익을 중간에 꺼내면 ${pc(n.early_rate)} 세금`, "낼 세금이 적은 사회초년생은 많이 넣어도 환급이 어느 선에서 멈춤"],
      start: <>증권사 앱에서 '연금저축펀드' 계좌 개설. 얼마까지 효과가 있는지는 <Link to="/plan">적립 계획</Link>에서 확인</> },
    { id: "isa", name: "ISA", one: "한 계좌 안에서 번 돈에 세금을 깎아 주는 통장",
      good: [`이익 ${w(n.isa_free)}까지 세금 0원, 총급여 ${w(n.isa_low_salary)} 이하(서민형)는 ${w(n.isa_free_low)}까지. 넘는 이익은 ${pc(n.isa_rate)}만`, "이익과 손해를 합쳐서 계산"],
      care: [`${n.isa_years}년은 유지해야 혜택`, `1년에 ${w(n.isa_year)}, 모두 ${w(n.isa_total)}까지 납입`, "미국 주식을 직접 살 수는 없고, 국내에 상장된 미국 ETF로 대신"],
      start: "증권사 앱에서 '중개형 ISA' 개설. 기간은 만든 날부터 세므로 조금이라도 먼저 만들어 두는 편이 유리" },
    { id: "irp", name: "IRP", one: "연금저축을 다 채운 뒤 추가로 세금을 돌려받는 계좌",
      good: [`연금저축과 합쳐 1년에 ${w(n.combined_limit)}까지 세금 혜택. 연금저축을 ${w(n.pension_limit)} 채웠다면 ${w(n.combined_limit - n.pension_limit)} 추가`, "회사를 옮길 때 퇴직금을 받는 계좌로도 사용"],
      care: ["중간에 일부만 꺼내기가 연금저축보다 까다로움", "주식처럼 많이 움직이는 상품은 담을 수 있는 비율에 제한이 있음"], start: "연금저축 한도를 채우고도 여유가 있을 때" },
    { id: "us", name: "미국 주식 직접 사기", one: "일반 계좌로 미국 주식과 ETF를 사는 방법",
      good: [`1년 동안 판 이익이 ${w(n.us_free)}까지는 세금 0원. 매년 새로 생기는 한도`, "기간 제한 없이 언제든 꺼낼 수 있음"],
      care: [`${w(n.us_free)}을 넘는 이익에는 ${pc(n.us_rate)} 세금. 다음 해 5월에 직접 신고`, "환율이 내리면 주가가 그대로여도 원화로는 손해"],
      start: <>이익이 난 해에는 {w(n.us_free)}만큼 팔았다가 다시 사 두면 나중에 낼 세금이 줄어듦. <Link to="/tax">절세</Link>에서 남은 금액 확인</> },
  ] },
  { group: "무엇을 살까 (자산)", items: [
    { id: "etf", name: "ETF", one: "여러 회사를 한 번에 사는 묶음 상품",
      good: ["한 주만 사도 수십, 수백 개 회사에 나눠 투자", "한 회사가 망해도 전체가 크게 흔들리지 않음"], care: ["이름이 비슷해도 수수료가 다름", "'레버리지', '인버스'가 붙은 상품은 오래 모으는 용도가 아님"],
      start: "이름에 'S&P500'이 들어간 ETF가 미국 대표기업 500개를 담은 상품" },
    { id: "bond", name: "채권", one: "나라나 회사에 돈을 빌려주고 이자를 받는 것",
      good: ["주식보다 덜 흔들려 전체 자산이 출렁이는 폭을 줄여 줌", "경기가 나빠져 금리가 내리면 가격이 오르는 편"], care: ["금리가 오르면 가격이 내려감. 2022년에는 주식과 채권이 함께 하락"], start: "주식만으로 불안하면 전체의 일부를 국채 ETF로" },
    { id: "gold", name: "금", one: "주식이 흔들릴 때 함께 두는 자산. 돈의 가치가 떨어질 때 대비",
      good: ["주식과 다르게 움직일 때가 많아 함께 두면 충격이 줄어듦"], care: ["이자나 배당이 없음", "10년 가까이 제자리였던 때도 있음"], start: "한국거래소 금 계좌나 금 ETF로 적은 금액부터" },
    { id: "coin", name: "코인", one: "크게 오를 수도, 크게 잃을 수도 있는 자산",
      good: [`개인이 번 돈에 ${n.crypto_from.slice(0, 4)}년부터 세금이 붙을 예정, 그전까지는 세금 없음`], care: ["비트코인도 반 토막 넘게 떨어진 적이 여러 번", "없어져도 생활에 지장 없는 금액만"], start: "한다면 전체의 5% 안쪽으로. 정해 둔 비율을 넘으면 일부를 다른 자산으로" },
  ] },
];

export default function Learn() {
  const [n, setN] = useState<N | null>(null);
  const [error, setError] = useState("");
  const { user } = useAuth();
  useEffect(() => { api<N>("/public/numbers").then(setN).catch((e) => setError(e.message)); }, []);
  useEffect(() => { if (n && location.hash) document.querySelector(location.hash)?.scrollIntoView(); }, [n]);
  const all = n ? topics(n) : [];
  return (
    <section className="learn">
      <h2>배우기</h2>
      <p className="muted">내 연봉 기준으로 계좌 세 가지를 비교하고, 궁금한 개념은 한 쪽씩 읽어 보기</p>
      {error && <div className="error">{error}</div>}
      <h3 className="learn-group" id="macro">오늘의 거시경제</h3>
      <MacroToday />
      <h3 className="learn-group">계좌 기준 한눈에</h3>
      <div className="card" style={{ padding: "26px 28px" }}><RuleBoard cta={<Link className="btn" to={user ? "/plan" : "/signup"}>내 계획 세우기</Link>} /></div>
      {!n && !error && <div className="skel" style={{ height: 480, marginTop: 18 }} />}
      {all.map((g) => (
        <div key={g.group}>
          <h3 className="learn-group">{g.group}</h3>
          <div className="card learn-list">{g.items.map((t) => (
            <details key={t.id} id={t.id}>
              <summary><b>{t.name}</b><span>{t.one}</span></summary>
              <div className="learn-body">
                <div><h4>좋은 점</h4><ul>{t.good.map((x, i) => <li key={i}>{x}</li>)}</ul></div>
                <div><h4>조심할 점</h4><ul>{t.care.map((x, i) => <li key={i}>{x}</li>)}</ul></div>
                <div className="learn-start"><h4>시작은 이렇게</h4><p>{t.start}</p></div>
              </div>
            </details>
          ))}</div>
        </div>
      ))}
      {GROUPS.map((g) => (
        <div key={g}>
          <h3 className="learn-group">{g}</h3>
          <div className="card learn-concepts">{CONCEPTS.filter((c) => c.group === g).map((c) => (
            <Link key={c.id} to={`/learn/${c.id}`}><b>{c.title}</b><span>{c.one}</span></Link>
          ))}</div>
        </div>
      ))}
      {n && <p className="hint" style={{ marginTop: 16 }}>{n.year}년 세법 기준, {n.checked} 확인. 근거: {n.sources.map((s, i) => <span key={s.url}>{i > 0 && ", "}<a href={s.url} target="_blank" rel="noreferrer">{s.name}</a></span>)}. 특정 상품 추천이 아님</p>}
    </section>
  );
}
