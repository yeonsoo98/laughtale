import { useEffect, useState } from "react";
import { api } from "./api";

export type Calc = { price: number; macaulay: number; modified: number; convexity: number; after: number; exact: number; approx: number;
  approx_convex: number; by_years: { years: number; modified: number; change: number }[] };
export type RateSeries = { key: string; name: string; source: string; asof: string | null; points: { date: string; value: number }[] };
export type Rates = { series: RateSeries[]; unavailable: { key: string; name: string; why: string }[] };
export type Etfs = { names: Record<string, string>; rows: ({ year: number } & Record<string, number | null>)[]; asof: string; partial_year: number };

/** 채권 계산 (서버 modules/macro/bond 하나만 씀). 입력을 바꾸면 잠깐 기다렸다가 다시 */
export function useBondCalc(coupon: number, ytm: number, years: number, dy: number) {
  const [d, setD] = useState<Calc | null>(null);
  useEffect(() => {
    const t = setTimeout(() => api<Calc>(`/public/bond/calc?coupon=${coupon}&ytm=${ytm}&years=${years}&dy=${dy}`).then(setD, () => {}), 200);
    return () => clearTimeout(t);
  }, [coupon, ytm, years, dy]);
  return d;
}

export function useRates(keys: string, years: number) {
  const [d, setD] = useState<Rates | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { setD(null); api<Rates>(`/public/rates?keys=${keys}&years=${years}`).then(setD, (e) => setError(e.message)); }, [keys, years]);
  return { d, error };
}

export function useBondEtfs() {
  const [d, setD] = useState<Etfs | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Etfs>("/public/bond/etfs").then(setD, (e) => setError(e.message)); }, []);
  return { d, error };
}

export const RATE_COLORS: Record<string, string> = { UST3M: "#b4bac3", UST2Y: "#9aa2ad", UST10Y: "#0a6b4f", UST30Y: "#085540", KTB3Y: "#b08a2e", KTB10Y: "#7a5a12" };
export const pp = (v: number, d = 2) => `${v.toFixed(d)}%`;
