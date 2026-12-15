import { useState } from "react";
import { api } from "../lib/api";

type Credit = {
  eligible_pension_savings: number; eligible_total: number; rate: number;
  credit: number; room_left: number; verified: boolean;
};

const won = (v: number) => `${Math.round(v).toLocaleString()}원`;

export default function Tax() {
  const [ps, setPs] = useState(6_000_000);
  const [irp, setIrp] = useState(3_000_000);
  const [salary, setSalary] = useState(50_000_000);
  const [res, setRes] = useState<Credit | null>(null);
  const [error, setError] = useState("");

  const calc = async () => {
    setError("");
    try {
      setRes(await api<Credit>("/tax/pension-credit", { method: "POST", json: { pension_savings: ps, irp, gross_salary: salary } }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "실패");
    }
  };

  return (
    <section>
      <h2>절세</h2>
      <p className="muted">연금저축 및 IRP 세액공제 (ISA, 해외주식 양도세, 배당 과세는 2단계)</p>
      <table className="form-table">
        <tbody>
          <tr><th>연금저축 납입액 (연)</th><td><input type="number" value={ps} onChange={(e) => setPs(+e.target.value)} /></td></tr>
          <tr><th>IRP 납입액 (연)</th><td><input type="number" value={irp} onChange={(e) => setIrp(+e.target.value)} /></td></tr>
          <tr><th>총급여 (연)</th><td><input type="number" value={salary} onChange={(e) => setSalary(+e.target.value)} /></td></tr>
        </tbody>
      </table>
      <button onClick={calc}>계산</button>
      {error && <div className="error">{error}</div>}
      {res && (
        <>
          {!res.verified && <div className="warn">세법 수치 공식 출처 검증 전 (2단계에서 확정 예정). 참고용</div>}
          <table className="stats">
            <thead><tr><th>공제 대상 금액</th><th>공제율</th><th>예상 세액공제</th><th>한도까지 추가 납입 가능</th></tr></thead>
            <tbody><tr>
              <td>{won(res.eligible_total)}</td><td>{(res.rate * 100).toFixed(1)}%</td>
              <td className="up">{won(res.credit)}</td><td>{won(res.room_left)}</td>
            </tr></tbody>
          </table>
        </>
      )}
    </section>
  );
}
