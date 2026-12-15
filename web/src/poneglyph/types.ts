// backend/src/laughtale/poneglyph/spec.py 와 같은 구조
export type Format = "text" | "number" | "won" | "won_compact" | "usd" | "usd_compact" | "x" | "pct" | "signed_pct" | "qty";
export type Tone = "up" | "down" | "neutral";
export type Figure = { key: string; label: string; value: number | string; format: Format; tone: Tone };
export type Column = { key: string; label: string; format: Format; tone_by_sign: boolean; bar: boolean };
export type Table = { title: string; note: string; columns: Column[]; rows: Record<string, unknown>[]; total: Record<string, unknown> | null };
export type Chart = { kind: "hbar" | "line" | "dumbbell" | "scatter" | "heatmap"; title: string; note: string; data: Record<string, any>[]; format: Format; ref?: number | null };
export type Source = { name: string; method: string; url: string };
export type Page = {
  title: string; asof: string; subtitle: string; lead: string; figures: Figure[];
  table: Table | null; charts: Chart[]; insights: string[]; sources: Source[]; empty: string;
};
