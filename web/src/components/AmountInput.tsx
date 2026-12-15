import { wonCompact } from "../poneglyph/format";

/** 금액 입력: 쉼표로 보이고 옆에 '1,000만원' 처럼 읽기 쉬운 값 */
export function AmountInput({ value, onChange, currency = "KRW", width = 150 }: { value: number; onChange: (v: number) => void; currency?: string; width?: number }) {
  const text = value ? value.toLocaleString("ko-KR") : "";
  return (
    <span className="amount">
      <input inputMode="numeric" style={{ width }} value={text}
        onChange={(e) => { const n = Number(e.target.value.replace(/[^0-9.]/g, "")); onChange(Number.isFinite(n) ? n : 0); }} />
      <span className="muted">{currency === "KRW" ? (value ? wonCompact(value) : "0원") : `$${(value || 0).toLocaleString("en-US")}`}</span>
    </span>
  );
}
