import { Link } from "react-router-dom";
import { SavingSim } from "../components/SavingSim";
import { useAuth } from "../lib/auth";

export default function Try() {
  const { user } = useAuth();
  return (
    <section>
      <h2>매달 모았다면</h2>
      <p className="muted">월급날마다 같은 금액을 샀을 때 지금 얼마가 됐을지 실제 시세로 계산</p>
      <div className="card" style={{ marginTop: 18 }}><SavingSim custom /></div>
      <p className="try-next">{user ? <>나도 매달 얼마씩 넣을지 정하려면 <Link to="/plan">적립 계획</Link></> : <>내 월급으로 계획을 세우고 매달 지켰는지 확인하려면 <Link to="/signup">가입</Link></>}</p>
    </section>
  );
}
