/** 숫자 표시 (통화별). 원화는 정수, 달러는 소수 둘째 자리 */
export const price = (v: number | null | undefined, ccy: string) =>
  v == null ? "-" : ccy === "KRW" ? Math.round(v).toLocaleString("ko-KR") : v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const eps = (v: number | null | undefined, ccy: string) => (v == null ? "-" : ccy === "KRW" ? Math.round(v).toLocaleString("ko-KR") : v.toFixed(2));
export const sp = (v: number | null | undefined, d = 2) => (v == null || !Number.isFinite(v) ? "-" : `${v > 0 ? "+" : ""}${v.toFixed(d)}%`);
export const tone = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? "up" : "down");
export const xx = (v: number | null | undefined) => (v == null || !Number.isFinite(v) ? "-" : `${v.toFixed(1)}배`);
