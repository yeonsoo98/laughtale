import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { wonCompact } from "../poneglyph/format";
import { AmountInput } from "./AmountInput";
import { Icon } from "./Icon";
import { BUCKETS, type Bucket, type PlanInput, type PlanResult } from "./PlanCalc";

export type MonthBucket = { key: Bucket; goal: number; done: number; marked: number };
export type PlanState = {
  locked?: boolean; paid_typed?: boolean;
  plan: PlanInput | null; salary: number | null; result: PlanResult | null;
  progress: { month: string; streak: number; history: { month: string; amount: number; buckets: MonthBucket[] }[]; buckets: MonthBucket[]; goal: number; done: number };
};
type Amounts = Partial<Record<Bucket, number>>;
const won = (v: number) => (v ? wonCompact(v) : "0원");

/** 이번 달 계획만큼 넣었는지 누르는 곳. 동그라미를 누르면 지난달도 표시 */
export function MonthCard({ s, onChange }: { s: PlanState; onChange?: (s: PlanState) => void }) {
  const g = s.progress;
  const [picked, setPicked] = useState(g.month);
  const [edit, setEdit] = useState<Amounts | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!s.plan) return (
    <section className="card month"><div className="row-between"><div><h3>매달 얼마씩 모을지 정하기</h3><p className="muted">연봉을 넣으면 연금저축, ISA에 얼마를 넣을 때 세금을 얼마 돌려받는지 계산</p></div><Link className="btn" to="/plan">적립 계획 세우기</Link></div></section>
  );
  if (s.locked) return (
    <section className="card month"><div className="row-between"><div><h3>이번 달 넣었는지 확인</h3><p className="muted">계획 대비 남은 금액, 12달 기록, 올해 쌓은 환급액은 유료 기능</p></div><a className="btn" href="/intro#price">무료와 유료 비교</a></div></section>
  );
  const cur = g.history.find((h) => h.month === picked) ?? g.history[g.history.length - 1];
  const now = cur.month === g.month, name = `${Number(cur.month.slice(5))}월`;
  const rows = cur.buckets.filter((b) => b.goal || b.done);
  const todo = rows.filter((b) => b.done < b.goal), left = todo.reduce((a, b) => a + b.goal - b.done, 0);
  const marked = rows.filter((b) => b.marked > 0);
  const r = s.result, more = r ? r.refund_year - r.refund_now : 0;
  const pick = (m: string) => { setPicked(m); setEdit(null); setError(""); };
  const send = async (amounts: Amounts) => {
    setBusy(true); setError("");
    try { const next = await api<PlanState>("/plan/deposits", { method: "PUT", json: { month: cur.month, amounts } }); setEdit(null); onChange?.(next); }
    catch (e) { setError(e instanceof Error ? e.message : "저장 실패"); }
    finally { setBusy(false); }
  };
  const all = (f: (b: MonthBucket) => number, list: MonthBucket[]) => Object.fromEntries(list.map((b) => [b.key, f(b)])) as Amounts;
  return (
    <section className="card month">
      <div className="row-between"><h3>{name} 적립</h3>{now ? <Link to="/plan" className="muted">계획 바꾸기</Link> : <button type="button" className="link" onClick={() => pick(g.month)}>이번 달로</button>}</div>
      <p className="month-say" aria-live="polite">{left > 0 ? <><b>{wonCompact(left)}</b> 남음</> : <b>{now ? "이번 달" : name} 계획 완료</b>}<span>계획 {won(g.goal)}, 넣은 돈 {won(cur.amount)}</span></p>
      <ul className="month-bars">{rows.map((b) => {
        const label = BUCKETS.find((x) => x.key === b.key)?.name ?? "";
        return <li key={b.key}><span><b>{label}</b><em>{won(b.done)} / {b.goal ? wonCompact(b.goal) : "계획 없음"}</em></span><i><u style={{ width: `${b.goal ? Math.min(100, (b.done / b.goal) * 100) : 100}%` }} /></i>
          {edit && <label className="month-edit"><span className="sr">{label} 넣은 금액</span><AmountInput value={edit[b.key] ?? 0} onChange={(v) => setEdit({ ...edit, [b.key]: v })} /></label>}</li>;
      })}</ul>
      {error && <div className="error">{error}</div>}
      <div className="month-act">
        {edit ? <><button type="button" disabled={busy} onClick={() => send(edit)}>이 금액으로 저장</button><button type="button" className="ghost" disabled={busy} onClick={() => setEdit(null)}>그만두기</button></>
          : <>{todo.length > 0 && <button type="button" disabled={busy} onClick={() => send(all((b) => b.goal, todo))}><Icon name="check" />{name} 계획대로 넣었음</button>}
            <button type="button" className="ghost" disabled={busy} onClick={() => setEdit(all((b) => b.marked || b.done, rows))}>금액이 다름</button>
            {marked.length > 0 && <button type="button" className="link" disabled={busy} onClick={() => send(all(() => 0, marked))}>표시 지우기</button>}</>}
      </div>
      {r && r.refund_year > 0 && (
        <div className="refund-now">
          <p><small>올해 쌓은 환급액 (연금 계좌에 넣은 {won(r.paid_year)} 기준)</small><b>{r.refund_now.toLocaleString("ko-KR")}원</b></p>
          <small>{more > 0 ? `12월까지 계획대로면 +${more.toLocaleString("ko-KR")}원` : "올해 계획만큼 다 채움"}</small>
          <i aria-hidden="true"><u style={{ width: `${Math.min(100, (r.refund_now / r.refund_year) * 100)}%` }} /></i>
          {s.paid_typed && <small className="wide">계좌에 직접 적은 올해 납입액으로 계산. 넣었음 표시는 여기에 더하지 않음</small>}
        </div>
      )}
      <div className="month-dots" role="group" aria-label={`최근 12달 중 ${g.history.filter((h) => h.amount > 0).length}달 적립`}>{g.history.map((h) => (
        <button type="button" key={h.month} className={`${h.amount > 0 ? "on" : ""}${h.month === cur.month ? " sel" : ""}`} aria-pressed={h.month === cur.month} aria-label={`${h.month}, ${h.amount ? wonCompact(h.amount) : "기록 없음"}`} onClick={() => pick(h.month)}><i />{Number(h.month.slice(5))}월</button>
      ))}</div>
      <p className="muted" style={{ marginBottom: 0 }}>{g.streak > 1 ? `${g.streak}달째 이어 가는 중. ` : ""}지난달은 동그라미를 눌러 표시. 같은 달에 입력한 매수와는 큰 쪽만 계산</p>
    </section>
  );
}
