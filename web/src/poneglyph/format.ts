import type { Format } from "./types";

/** 원화 간단 표기: 333.6조원, 1.23억원, 4,560만원, 12,300원 */
export function wonCompact(v: number): string {
  const a = Math.abs(v), s = v < 0 ? "-" : "";
  if (a >= 1e12) return `${s}${(a / 1e12).toLocaleString("ko-KR", { maximumFractionDigits: 1 })}조원`;
  if (a >= 1e8) return `${s}${(a / 1e8).toLocaleString("ko-KR", { maximumFractionDigits: 2 })}억원`;
  if (a >= 1e4) return `${s}${Math.round(a / 1e4).toLocaleString("ko-KR")}만원`;
  return `${s}${Math.round(a).toLocaleString("ko-KR")}원`;
}

/** 달러 간단 표기: $1.2T, $340.5B, $12.3M, $1,234 */
export function usdCompact(v: number): string {
  const a = Math.abs(v), s = v < 0 ? "-" : "";
  for (const [n, u] of [[1e12, "T"], [1e9, "B"], [1e6, "M"]] as const) if (a >= n) return `${s}$${(a / n).toFixed(1)}${u}`;
  return `${s}$${a.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
}

export function fmt(v: unknown, f: Format, compact = false): string {
  if (v === null || v === undefined || v === "") return "";
  if (typeof v !== "number") return String(v);
  switch (f) {
    case "won": return compact ? wonCompact(v) : `${Math.round(v).toLocaleString("ko-KR")}원`;
    case "won_compact": return wonCompact(v);
    case "usd": return `${v < 0 ? "-" : ""}$${Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    case "usd_compact": return usdCompact(v);
    case "x": return `${v.toFixed(1)}배`;
    case "pct": return `${v.toFixed(1)}%`;
    case "signed_pct": return `${v > 0 ? "+" : ""}${v.toFixed(1)}%`;
    case "qty": return v.toLocaleString("ko-KR", { maximumFractionDigits: 8 });
    case "number": return v.toLocaleString("ko-KR", { maximumFractionDigits: 2 });
    default: return String(v);
  }
}

export const toneOf = (v: unknown) => (typeof v === "number" ? (v > 0 ? "up" : v < 0 ? "down" : "") : "");
