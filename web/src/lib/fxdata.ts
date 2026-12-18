import { useEffect, useState } from "react";
import { api } from "./api";

export type HedgeRow = { years: number; from: string; usd: number; krw: number; fx: number };
export type Hedge = { symbol: string; name: string; asof: string; rows: HedgeRow[]; fx_source: string; notes: string[] };

/** 미국 대표 ETF 의 달러 수익률과 원화 수익률 (기간별 실제 시세) */
export function useHedge() {
  const [d, setD] = useState<Hedge | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Hedge>("/public/fx/hedge").then(setD, (e) => setError(e.message)); }, []);
  return { d, error };
}

export const pctS = (v: number, digits = 1) => `${v > 0 ? "+" : ""}${(v * 100).toFixed(digits)}%`;
export const tone = (v: number) => (v > 0 ? "up" : v < 0 ? "down" : "");
