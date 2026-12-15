import { useEffect, useState } from "react";
import { api } from "./api";
import type { Preset } from "./presets";

type Watch = { id: number; asset: { provider: string; symbol: string; name: string } };

/** 관심 종목 (시세가 있는 것만) → 종목 선택 목록용 */
export function useWatchAssets(): Preset[] {
  const [items, setItems] = useState<Preset[]>([]);
  useEffect(() => {
    api<Watch[]>("/watchlist")
      .then((ws) => setItems(ws.filter((w) => w.asset.provider !== "manual")
        .map((w) => ({ group: "관심 종목", label: w.asset.name || w.asset.symbol, provider: w.asset.provider, symbol: w.asset.symbol }))))
      .catch(() => setItems([]));
  }, []);
  return items;
}

export const KEY_RE = /^(yahoo|krx|upbit):[A-Za-z0-9.\-=^]+$/;
