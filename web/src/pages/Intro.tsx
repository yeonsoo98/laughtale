import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Plans } from "../lib/api";
import { useAuth } from "../lib/auth";
import { PublicPage } from "../components/PublicPage";

const won = (n: number) => `${n.toLocaleString("ko-KR")}원`;

/** 로그인 전 첫 화면. 무엇을 하는 서비스인지, 얼마인지만 */
export default function Intro() {
  const { user } = useAuth();
  const [plans, setPlans] = useState<Plans | null>(null);
  const [error, setError] = useState("");
  const [allowSignup, setAllowSignup] = useState(true);

  useEffect(() => {
    api<Plans>("/plans").then(setPlans).catch(() => setError("요금 정보를 불러오지 못함, 잠시 후 새로고침"));
    api<{ allow_signup: boolean }>("/auth/config").then((c) => setAllowSignup(c.allow_signup)).catch(() => {});
  }, []);

  return (
    <PublicPage>
      <h1>내 주식, 코인, 연금을 한 장으로 정리</h1>
      <p className="intro-lead">
        흩어진 계좌를 원화 기준으로 합쳐 보고, 올해 세금과 절세 한도를 확인하고,
        살 때의 판단을 기록해 나중에 맞았는지 채점하는 개인 자산 관리 서비스
      </p>
      <p className="intro-actions">
        {user ? <Link className="btn" to="/">내 자산 보기</Link>
          : <>{allowSignup && <Link className="btn" to="/signup">가입하고 시작</Link>}<Link to="/login">로그인</Link></>}
      </p>

      <h2>가입 없이 해보기</h2>
      <p>2020년 3월 코로나 저점에 샀다면 지금 얼마일까. <Link to="/try">그때 샀다면 계산해 보기</Link></p>

      <h2 id="price">기능과 요금</h2>
      {error && <div className="error">{error}</div>}
      {plans && (
        <>
          {!plans.enforced && <p className="ok">지금은 준비 기간이라 모든 기능 무료. 결제는 아직 받지 않음</p>}
          <div className="table-wrap">
            <table className="stats wide plans">
              <thead><tr><th>기능</th><th>내용</th><th>무료</th><th>유료</th></tr></thead>
              <tbody>
                {plans.features.map((f) => (
                  <tr key={f.key}><td>{f.label}</td><td className="wrap">{f.detail}</td><td>{f.pro ? "" : "가능"}</td><td>가능</td></tr>
                ))}
              </tbody>
              <tfoot><tr><td colSpan={2}>요금</td><td>0원</td><td>월 {won(plans.monthly)}<br />연 {won(plans.yearly)}</td></tr></tfoot>
            </table>
          </div>
          <p className="muted">무료와 유료 범위는 정식 공개 전에 바뀔 수 있음. 연 결제는 월 결제보다 {won(plans.monthly * 12 - plans.yearly)} 저렴</p>
        </>
      )}
    </PublicPage>
  );
}
