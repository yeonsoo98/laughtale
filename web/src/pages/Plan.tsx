import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MonthCard, type PlanState } from "../components/MonthCard";
import { DEFAULT_PLAN, PlanCalc, type PlanInput } from "../components/PlanCalc";
import { api } from "../lib/api";

export default function Plan() {
  const [s, setS] = useState<PlanState | null>(null);
  const [p, setP] = useState<PlanInput>(DEFAULT_PLAN);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const take = (r: PlanState) => { setS(r); setP(r.plan ?? { ...DEFAULT_PLAN, salary: r.salary ?? DEFAULT_PLAN.salary }); };
  useEffect(() => { api<PlanState>("/plan").then(take).catch((e) => setError(e.message)); }, []);
  const save = async () => {
    setError("");
    try { take(await api<PlanState>("/plan", { method: "PUT", json: p })); setMsg("저장 완료"); } catch (e) { setError(e instanceof Error ? e.message : "저장 실패"); }
  };
  return (
    <section>
      <h2>적립 계획</h2>
      <p className="muted">월급날 어디에 얼마씩 넣을지 정하고 매달 지켰는지 확인</p>
      {error && <div className="error">{error}</div>}
      {s && <div style={{ marginTop: 18 }}>{s.plan && <MonthCard s={s} onChange={setS} />}
        <div className="card" style={{ marginTop: 18, padding: 0, overflow: "hidden" }}>
          <PlanCalc detail value={p} onChange={(v) => { setP(v); setMsg(""); }} foot={<div className="calc-foot"><button onClick={save}>이 계획으로 저장</button>{msg && <span className="ok-text">{msg}</span>}</div>} />
        </div>
        <p className="muted" style={{ marginTop: 14 }}>계좌별 한도와 조건은 <Link to="/learn">계좌 기준 한눈에</Link>, 무엇을 살지 고민이면 <Link to="/try">매달 모았다면</Link></p>
      </div>}
    </section>
  );
}
