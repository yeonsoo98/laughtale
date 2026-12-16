import { PlanTable } from "../components/PlanTable";
import { RuleBoard } from "../components/RuleBoard";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Plans } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Icon } from "../components/Icon";
import { DEFAULT_PLAN, PlanCalc, type PlanInput } from "../components/PlanCalc";
import { FairPreview, MonthPreview } from "../components/Previews";
import { LegalFooter, PublicNav } from "../components/PublicPage";
import { SavingSim } from "../components/SavingSim";
import { wonCompact } from "../poneglyph/format";

const won = (n: number) => `${n.toLocaleString("ko-KR")}원`;
const FAQ: [string, string][] = [
  ["투자를 한 번도 안 해 봤는데 쓸 수 있나", "그런 사람을 위한 서비스. 연봉과 매달 모을 수 있는 돈만 알면 시작 가능"],
  ["증권사 계좌가 자동으로 연결되나", "아직 아님. 지금은 산 내역을 직접 입력하거나 파일로 올리는 방식"],
  ["계좌번호나 비밀번호를 넣어야 하나", "필요 없음. 구분할 계좌 이름과 종류만 입력"],
  ["무엇을 사라고 알려 주나", "특정 상품을 추천하지 않음. 계좌의 장단점과 과거 결과를 보고 직접 결정"],
  ["탈퇴하면 데이터는 어떻게 되나", "계좌, 거래, 기록을 바로 삭제. 탈퇴 전에 전체 기록을 파일로 받을 수 있음"],
];
export default function Intro() {
  const { user } = useAuth();
  const [plans, setPlans] = useState<Plans | null>(null);
  const [error, setError] = useState("");
  const [allowSignup, setAllowSignup] = useState(true);
  const [p, setP] = useState<PlanInput>(DEFAULT_PLAN);
  useEffect(() => {
    api<Plans>("/plans").then(setPlans).catch(() => setError("요금 정보를 불러오지 못함, 잠시 후 새로고침"));
    api<{ allow_signup: boolean }>("/auth/config").then((c) => setAllowSignup(c.allow_signup)).catch(() => {});
  }, []);
  useEffect(() => { if (plans && window.location.hash) document.querySelector(window.location.hash)?.scrollIntoView(); }, [plans]);
  const cta = user ? <Link className="btn big" to="/plan">내 적립 계획 보기</Link> : allowSignup ? <Link className="btn big" to="/signup">무료로 시작</Link> : <Link className="btn big" to="/login">로그인</Link>;

  return (
    <div className="lp">
      <PublicNav />
      <section className="lp-hero">
        <div className="lp-in">
          <h1>첫 월급부터,<br />매달 얼마씩 어디에 넣을지</h1>
          <p>연금저축, ISA, IRP가 처음이어도 괜찮음. 연봉 구간만 고르면 돌려받을 세금까지 계산</p>
          <div className="lp-calc"><PlanCalc value={p} onChange={setP} foot={<div className="calc-foot">{cta}</div>} /></div>
        </div>
      </section>

      <section className="lp-in lp-rules" id="rules">
        <h2>내 연봉이면 얼마까지 받나</h2>
        <p>연금저축, IRP, ISA는 나라가 정한 한도와 조건이 다름. 연봉을 누르면 내 기준만 표시</p>
        <RuleBoard key={p.salary} salary={p.salary} />
      </section>

      <section className="lp-sim" id="try">
        <div className="lp-in">
          <h2>매달 모았다면 지금 얼마일까</h2>
          <p>오를 때도 내릴 때도 같은 날 같은 금액. 채권, 금, 코인을 섞으면 덜 흔들렸는지도 직접 확인</p>
          <div className="card"><SavingSim /></div>
          <p style={{ textAlign: "center" }}><Link to="/try" className="lp-more">비율을 바꿔 매달 모았다면 계산해 보기</Link></p>
        </div>
      </section>

      <section className="lp-in lp-row">
        <div><h2>이번 달도 넣었는지<br />한눈에</h2><p>정한 금액 중 얼마를 넣었는지, 몇 달째 이어 왔는지 표시. 여러 증권사에 흩어진 계좌도 원화로 합쳐서 확인</p></div>
        <MonthPreview />
      </section>
      <section className="lp-in lp-row flip">
        <div><h2>사고 싶은 회사,<br />지금 비싼 건 아닌지</h2><p>어려운 재무제표 대신 한 줄로. 지난 10년과 비교해 싼 편인지, 평소 수준인지, 비싼 편인지 알려 주고 이유도 함께 설명</p></div>
        <FairPreview />
      </section>

      <section className="lp-price" id="price">
        <div className="lp-in">
          <h2>계획은 무료, 챙기기는 유료</h2>
          {error && <div className="error">{error}</div>}
          {plans && (
            <>
              {!plans.enforced && <p className="lp-open">지금은 준비 기간이라 모든 기능 무료. 결제는 아직 받지 않음</p>}
              <PlanTable plans={plans} salary={p.salary} />
              <p className="muted">무료와 유료 범위는 정식 공개 전에 바뀔 수 있음</p>
            </>
          )}
        </div>
      </section>

      <section className="lp-in lp-faq">
        <h2>자주 묻는 질문</h2>
        <div>{FAQ.map(([q, a]) => <details key={q}><summary>{q}</summary><p>{a}</p></details>)}</div>
      </section>
      <section className="lp-end"><div className="lp-in"><h2>이번 달 월급부터 시작</h2>{cta}</div></section>
      <div className="lp-in"><LegalFooter /></div>
    </div>
  );
}
