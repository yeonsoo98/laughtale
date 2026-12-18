import { useEffect, useState } from "react";
import { api } from "./api";

export type Zig = { index: number; leveraged: number; naive: number };
export type Pt = { date: string; value: number };
export type Sim = { period: string; label: string; from: string; to: string; fee: number; index: Pt[]; x2: Pt[]; x3: Pt[]; actual: Pt[] | null;
  summary: { index: number; x2: number; x3: number; naive3: number; dd_index: number; dd_x3: number; actual3: number | null }; sources: string };
export type LevRule = { key: string; title: string; body: string; verified: string | boolean; source: { name: string; url: string } };

export function useZig(days: number, move: number, lev: number) {
  const [d, setD] = useState<Zig | null>(null);
  useEffect(() => { const t = setTimeout(() => api<Zig>(`/public/leverage/zigzag?days=${days}&move=${move}&lev=${lev}`).then(setD, () => {}), 150); return () => clearTimeout(t); }, [days, move, lev]);
  return d;
}

export function useSim(period: string) {
  const [d, setD] = useState<Sim | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { setD(null); setError(""); api<Sim>(`/public/leverage/sim?period=${period}`).then(setD, (e) => setError(e.message)); }, [period]);
  return { d, error };
}

export const PERIODS: [string, string][] = [["recent", "최근 10년"], ["covid", "코로나 2020"], ["hike", "금리 인상 2022"], ["gfc", "금융위기 2008"], ["dotcom", "닷컴 붕괴 2000"]];
export const pct0 = (v: number) => `${v > 0 ? "+" : ""}${(v * 100).toFixed(0)}%`;
