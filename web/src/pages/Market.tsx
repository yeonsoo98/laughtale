import { useEffect, useMemo, useState } from "react";
import { api, type Bar } from "../lib/api";
import { PRESETS, type Preset } from "../lib/presets";
import { AssetPicker } from "../components/AssetPicker";
import { CandleChart } from "../components/PriceChart";

const RANGES = [
  { label: "3개월", days: 90 }, { label: "1년", days: 365 }, { label: "3년", days: 365 * 3 }, { label: "5년", days: 365 * 5 },
];

type Watch = { id: number; memo: string; asset: { id: number; provider: string; symbol: string; name: string } };
const GROUP_CLASS: Record<string, string> = {
  "국내 주식": "equity", "미국 주식": "etf", "코인": "crypto", "채권": "bond", "금": "gold", "원자재": "commodity", "환율": "fx",
};

export default function Market() {
  const [asset, setAsset] = useState<Preset>(PRESETS[2]);
  const [watch, setWatch] = useState<Watch[]>([]);
  const loadWatch = () => api<Watch[]>("/watchlist").then(setWatch).catch(() => setWatch([]));
  useEffect(() => { loadWatch(); }, []);
  const watched = watch.find((w) => w.asset.provider === asset.provider && w.asset.symbol === asset.symbol);
  const toggleWatch = async () => {
    try {
      if (watched) {
        await api(`/watchlist/${watched.id}`, { method: "DELETE" });
      } else {
        const a = await api<{ id: number }>("/assets", { method: "POST", json: {
          provider: asset.provider, symbol: asset.symbol, name: asset.label, asset_class: GROUP_CLASS[asset.group] ?? "other",
        } });
        await api("/watchlist", { method: "POST", json: { asset_id: a.id } });
      }
      loadWatch();
    } catch (e) { setError(e instanceof Error ? e.message : "관심 종목 변경 실패"); }
  };
  const extra: Preset[] = watch.map((w) => ({ group: "관심 종목", label: w.asset.name || w.asset.symbol, provider: w.asset.provider, symbol: w.asset.symbol }));
  const [days, setDays] = useState(365);
  const [bars, setBars] = useState<Bar[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const start = new Date(Date.now() - days * 86400_000).toISOString().slice(0, 10);
    setLoading(true);
    setError("");
    api<Bar[]>(`/market/bars?provider=${asset.provider}&symbol=${encodeURIComponent(asset.symbol)}&start=${start}`)
      .then(setBars)
      .catch((e) => { setBars([]); setError(e.message); })
      .finally(() => setLoading(false));
  }, [asset, days]);

  const stats = useMemo(() => {
    if (bars.length < 2) return null;
    const first = bars[0].close, last = bars[bars.length - 1].close, prev = bars[bars.length - 2].close;
    return { last, day: (last / prev - 1) * 100, period: (last / first - 1) * 100 };
  }, [bars]);

  return (
    <section>
      <h2>시세</h2>
      <div className="toolbar">
        <AssetPicker value={asset} onChange={setAsset} extra={extra} />
        <button className="ghost" onClick={toggleWatch} title="관심 종목은 매일 장 마감 후 시세를 미리 받아 둠">
          {watched ? "관심 종목 해제" : "관심 종목 추가"}
        </button>
        <div className="seg">
          {RANGES.map((r) => (
            <button key={r.days} className={r.days === days ? "on" : ""} onClick={() => setDays(r.days)}>{r.label}</button>
          ))}
        </div>
        {loading && <span className="muted">불러오는 중</span>}
      </div>
      {stats && (
        <table className="stats">
          <thead><tr><th>현재가</th><th>전일 대비</th><th>기간 수익률</th><th>데이터</th></tr></thead>
          <tbody><tr>
            <td>{stats.last.toLocaleString(undefined, { maximumFractionDigits: 2 })}</td>
            <td className={stats.day >= 0 ? "up" : "down"}>{stats.day.toFixed(2)}%</td>
            <td className={stats.period >= 0 ? "up" : "down"}>{stats.period.toFixed(2)}%</td>
            <td className="muted">{asset.provider} / {asset.symbol} / {bars.length}일</td>
          </tr></tbody>
        </table>
      )}
      {error && <div className="error">{error}</div>}
      <div className="panel"><CandleChart bars={bars} /></div>
    </section>
  );
}
