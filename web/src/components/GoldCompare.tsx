import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { wonCompact } from "../poneglyph/format";
import { AmountInput } from "./AmountInput";
import { Knob } from "./LearnPage";

type Row = { key: string; name: string; before_tax: number; fees: number; tax: number; after_tax: number; gap: number; note: string; checked: boolean };
type Out = {
  rows: Row[]; checked: boolean; fees_checked: boolean; withdraw: { vat: number; fee: number; total: number; bars: number; unit_g: number; checked: boolean; fee_checked: boolean };
  assumptions: string[]; sources: { name: string; url: string }[]; price: { per_g: number; date: string; source: string } | null;
};
const won = (v: number) => `${Math.round(v).toLocaleString("ko-KR")}원`;
const Pending = ({ why }: { why: string }) => <em className="rb-pending" title={why}>확인 중</em>;

/** 금을 어디서 사면 세금이 적은가: 금액, 기간, 가정 수익률을 바꾸면 세후 금액과 차이를 원 단위로 */
export function GoldCompare({ compact = false }: { compact?: boolean }) {
  const [amount, setAmount] = useState(10_000_000);
  const [years, setYears] = useState(5);
  const [ret, setRet] = useState(5);
  const [fee, setFee] = useState(0.2);
  const [low, setLow] = useState(false);
  const [out, setOut] = useState<Out | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const t = setTimeout(() => {
      api<Out>("/public/gold/compare", { method: "POST", json: { amount: Math.max(amount, 100_000), years, annual_return: ret / 100, etf_fee: fee / 100, isa_low_income: low } })
        .then((r) => { setOut(r); setError(""); }).catch((e) => setError(e.message));
    }, 250);
    return () => clearTimeout(t);
  }, [amount, years, ret, fee, low]);
  const best = out?.rows.reduce((a, b) => (b.after_tax > a.after_tax ? b : a));
  const worst = out?.rows.reduce((a, b) => (b.after_tax < a.after_tax ? b : a));
  return (
    <div className="gold">
      <div className="gold-in">
        <label className="lp-knob"><span>처음 넣는 돈</span><AmountInput value={amount} onChange={setAmount} width={160} /></label>
        <Knob label="보유 기간" value={years} onChange={setYears} min={1} max={20} step={1} unit="년" />
        <Knob label="금 가격 연 상승률 (가정)" value={ret} onChange={setRet} min={-5} max={15} step={1} unit="%" />
        {!compact && <Knob label="금 ETF 1년 보수 (가정)" value={fee} onChange={setFee} min={0} max={0.8} step={0.05} unit="%" />}
        {!compact && <label className="check"><input type="checkbox" checked={low} onChange={(e) => setLow(e.target.checked)} />ISA 서민형 (총급여 5,000만원 이하)</label>}
      </div>
      {error && <div className="error">{error}</div>}
      {out && best && worst && (
        <>
          <p className="lp-say">이 가정이면 <b>{best.name}</b>에 가장 많이 남고, {worst.name}보다 <b>{wonCompact(best.after_tax - worst.after_tax)}</b> 많음</p>
          <div className="table-wrap">
            <table className="lp-table">
              <thead><tr><th>어디서</th><th>수수료{!out.fees_checked && <sup title="증권사, 상품마다 달라 예시값">*</sup>}</th><th>세금</th><th>손에 남는 돈</th><th>차이</th></tr></thead>
              <tbody>{out.rows.map((r) => (
                <tr key={r.key} className={r.key === best.key ? "on" : undefined}>
                  <td>{r.name}{!r.checked && <> <Pending why="세율을 공식 원문으로 아직 확인하지 못함" /></>}<small className="gold-note">{r.note}</small></td>
                  <td className="nowrap">{wonCompact(r.fees)}</td><td className="nowrap">{wonCompact(r.tax)}</td><td className="nowrap"><b>{wonCompact(r.after_tax)}</b></td><td className="nowrap">{r.gap === 0 ? "-" : wonCompact(r.gap)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          {!out.fees_checked && <p className="hint">* 수수료, 보관료, ETF 보수는 증권사와 상품마다 달라 예시값 (확인 중). 정확한 값은 쓰는 증권사 고시표로</p>}
          <p className="hint">KRX 금을 팔지 않고 실물로 꺼내면 산 값의 10%인 부가세 {won(out.withdraw.vat)}{out.withdraw.bars > 0 && ` + 인출 수수료 약 ${won(out.withdraw.fee)} (${out.withdraw.unit_g}g 단위 ${out.withdraw.bars}개)`}가 더 듦{!out.withdraw.checked && " (확인 중)"}</p>
          {!compact && <ul className="hint gold-assume">{out.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>}
          <p className="hint">{out.price ? `KRX 금 1g ${won(out.price.per_g)} (${out.price.date}, ${out.price.source}). ` : ""}근거: {out.sources.map((s, i) => <span key={s.url}>{i > 0 && ", "}<a href={s.url} target="_blank" rel="noreferrer">{s.name}</a></span>)}</p>
        </>
      )}
    </div>
  );
}
