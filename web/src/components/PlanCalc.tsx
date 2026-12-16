import { useEffect, useState, type ReactNode } from "react";
import { api } from "../lib/api";
import { bandName, bandOf, useBoard } from "../lib/board";
import { wonCompact } from "../poneglyph/format";
import { AmountInput } from "./AmountInput";

export type Bucket = "pension_savings" | "isa" | "irp" | "general";
export type PlanInput = { salary: number; decided_tax: number | null } & Record<Bucket, number>;
export type PlanResult = {
  monthly: number; yearly: number; locked: number; refund: number; credit: number; rate: number; capped: boolean; useful_monthly: number; tax: number; tax_known: boolean; tax_checked: boolean;
  months_left: number; paid_year: number; refund_now: number; refund_year: number;
  limits: { key: string; label: string; used: number; limit: number }[]; isa_low_income: boolean; notes: { tone: string; text: string }[];
};

export const BUCKETS: { key: Bucket; name: string; hint: string; max: number }[] = [
  { key: "pension_savings", name: "연금저축", hint: "세금 환급, 55세까지 묶임", max: 1_000_000 },
  { key: "isa", name: "ISA", hint: "이익에 세금 혜택, 3년 유지", max: 2_000_000 },
  { key: "irp", name: "IRP", hint: "연금저축을 채운 뒤 추가 환급", max: 1_000_000 },
  { key: "general", name: "미국 주식 등 일반 계좌", hint: "언제든 꺼낼 수 있음", max: 2_000_000 },
];
const M = 10_000;
const FILL: [string, Record<Bucket, number>][] = [
  ["월 30만원", { pension_savings: 15 * M, isa: 10 * M, irp: 0, general: 5 * M }],
  ["월 50만원", { pension_savings: 20 * M, isa: 20 * M, irp: 0, general: 10 * M }],
  ["월 100만원", { pension_savings: 50 * M, isa: 30 * M, irp: 0, general: 20 * M }],
  ["월 150만원", { pension_savings: 50 * M, isa: 50 * M, irp: 25 * M, general: 25 * M }],
];
export const DEFAULT_PLAN: PlanInput = { salary: 35_000_000, decided_tax: null, ...FILL[2][1] };

/** 계좌별로 매달 넣을 돈을 움직이면 돌려받는 세금과 묶이는 돈을 바로 계산 */
export function PlanCalc({ value, onChange, foot, detail = false }: { value: PlanInput; onChange: (p: PlanInput) => void; foot?: ReactNode; detail?: boolean }) {
  const [r, setR] = useState<PlanResult | null>(null);
  const [error, setError] = useState("");
  const { board } = useBoard();
  const band = board ? bandOf(board.bands, value.salary) : -1;
  const body = JSON.stringify(value);
  useEffect(() => {
    let live = true;
    const t = setTimeout(() => {
      api<PlanResult>("/public/plan", { method: "POST", json: JSON.parse(body) })
        .then((x) => { if (live) { setR(x); setError(""); } }).catch((e) => { if (live) setError(e.message); });
    }, 150);
    return () => { live = false; clearTimeout(t); };
  }, [body]);
  const set = (k: Bucket, v: number) => onChange({ ...value, [k]: v });
  const filled = FILL.find(([, f]) => BUCKETS.every((b) => f[b.key] === value[b.key]))?.[0];

  return (
    <div className="calc">
      <div className="calc-in">
        <div>
          <p style={{ fontWeight: 600, marginBottom: 8 }}>내 연봉 <span className="muted">세금 떼기 전 1년치</span></p>
          <div className="calc-bands" role="group" aria-label="연봉 구간">{board ? board.bands.map((b, i) => <button key={b.lo} type="button" className={i === band ? "on" : ""} aria-pressed={i === band} onClick={() => onChange({ ...value, salary: b.salary })}>{bandName(b)}</button>) : <div className="skel" style={{ height: 92, gridColumn: "1 / -1" }} />}</div>
          <label className="calc-salary"><b>정확히 알면 입력</b><AmountInput value={value.salary} onChange={(salary) => onChange({ ...value, salary })} /></label>
          {value.salary > 0 && value.salary < 10_000_000 && <p className="calc-warn">월급을 넣었는지 확인. 여기는 1년치 금액</p>}
        </div>
        <p style={{ fontWeight: 600, marginBottom: -8 }}>매달 넣을 돈</p>
        <div className="calc-fill" role="group" aria-label="예시로 채우기">{FILL.map(([l, f]) => <button key={l} type="button" className={`chip-btn${filled === l ? " on" : ""}`} aria-pressed={filled === l} onClick={() => onChange({ ...value, ...f })}>{l}</button>)}</div>
        {BUCKETS.map((b) => (
          <label key={b.key} className="calc-row">
            <span><b>{b.name}</b><small>{b.hint}</small></span>
            <strong>{value[b.key] ? wonCompact(value[b.key]) : "0원"}</strong>
            <input type="range" min={0} max={b.max} step={50_000} value={Math.min(value[b.key], b.max)} aria-label={`${b.name} 월 납입액`}
              style={{ "--p": `${Math.min(100, (value[b.key] / b.max) * 100)}%` } as React.CSSProperties} onChange={(e) => set(b.key, Number(e.target.value))} />
          </label>
        ))}
        {detail && (
          <details className="manual"><summary>결정세액을 알면 더 정확</summary>
            <label className="calc-salary"><b>결정세액 (연)</b><AmountInput value={value.decided_tax ?? 0} onChange={(v) => onChange({ ...value, decided_tax: v || null })} /></label>
            <p className="hint">작년 원천징수영수증에서 확인. 중소기업 취업자 소득세 감면을 받고 있으면 꼭 이 값을 입력</p>
          </details>
        )}
      </div>
      <div className="calc-out" aria-live="polite">
        {error ? <div className="error">{error}</div> : !r ? <div className="skel" style={{ height: 220 }} /> : (
          <>
            <p>1년 동안 넣으면 돌려받을 세금</p>
            <p className="calc-big">{r.refund ? `약 ${wonCompact(r.refund)}` : "0원"}</p>
            <dl>
              <div><dt>매달 모으는 돈</dt><dd>{wonCompact(r.monthly)}</dd></div>
              <div><dt>1년이면</dt><dd>{wonCompact(r.yearly)}</dd></div>
              <div><dt>올해 연말정산 ({r.paid_year ? "이미 넣은 돈 포함" : `남은 ${r.months_left}개월만 넣으면`})</dt><dd>{r.refund_year ? `약 ${wonCompact(r.refund_year)}` : "0원"}</dd></div>
              <div><dt>55세까지 묶이는 돈</dt><dd>월 {r.locked ? wonCompact(r.locked) : "0원"}</dd></div>
              <div><dt>올해 낼 세금 {r.tax_known ? "(입력값)" : r.tax_checked ? "(어림값)" : "(확인 중)"}</dt><dd>{r.tax ? wonCompact(r.tax) : "0원"}</dd></div>
            </dl>
            {r.notes.map((n) => <p key={n.text} className={`calc-note ${n.tone}`}>{n.text}</p>)}
            <p className="calc-fine">혼자 사는 직장인 기준 어림값. 카드, 보험, 월세 공제가 있으면 낼 세금이 줄어 환급도 적어질 수 있음</p>
          </>
        )}
        {foot}
      </div>
    </div>
  );
}
