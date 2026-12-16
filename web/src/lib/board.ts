import { useEffect, useState } from "react";
import { api } from "./api";

export type Band = { lo: number; hi: number | null; salary: number; rate: number; tax: number; refund: number; refund_lo: number; refund_hi: number; useful_monthly: number; isa_free: number };
export type Board = {
  year: number; checked: string; tax_checked: boolean; bands: Band[];
  pension: { credit_limit: number; combined_limit: number; pay_limit: number; age: number; years: number; early_rate: number };
  irp: { reasons: string; risky_limit: number; risky_checked: boolean };
  isa: { year_limit: number; total_limit: number; years: number; age: number; rate: number };
  sources: { name: string; url: string }[];
};

let cache: Promise<Board> | null = null;
/** 세법 기준표. 여러 부품이 함께 쓰므로 한 번만 받음 */
export function useBoard(): { board: Board | null; error: string } {
  const [board, setBoard] = useState<Board | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    cache ??= api<Board>("/public/accounts");
    cache.then((b) => { if (live) setBoard(b); }, (e) => { cache = null; if (live) setError(e.message); });
    return () => { live = false; };
  }, []);
  return { board, error };
}

const man = (v: number) => `${(v / 10_000).toLocaleString("ko-KR")}만`;
/** 3,000만 이하 / 3,000만~4,000만 / 7,000만 초과 */
export const bandName = (b: Band) => (b.hi === null ? `${man(b.lo)} 초과` : b.lo === 0 ? `${man(b.hi)} 이하` : `${man(b.lo)}~${man(b.hi)}`);
export const bandOf = (bands: Band[], salary: number) => bands.findIndex((b) => b.hi === null || salary <= b.hi);
export const pct = (r: number) => `${Math.round(r * 1000) / 10}%`;
