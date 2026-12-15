import { useEffect, useMemo, useState } from "react";
import { api, type Bar } from "../lib/api";
import { PRESETS, type Preset } from "../lib/presets";
import { AssetSearch } from "../components/AssetSearch";
import { usePersistentState } from "../lib/persist";
import { CandleChart } from "../components/PriceChart";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";

const RANGES = [
  { label: "3개월", days: 90 }, { label: "1년", days: 365 }, { label: "3년", days: 365 * 3 }, { label: "5년", days: 365 * 5 },
];

type Watch = { id: number; memo: string; asset: { id: number; provider: string; symbol: string; name: string } };
const GROUP_CLASS: Record<string, string> = {
  "국내 주식": "equity", "미국 주식": "etf", "코인": "crypto", "채권": "bond", "금": "gold", "원자재": "commodity", "환율": "fx",
};

export default function Market() {
  const [asset, setAsset] = usePersistentState<Preset>("market.asset", PRESETS[2]);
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
          provider: asset.provider, symbol: asset.symbol, name: asset.label, asset_class: asset.asset_class ?? GROUP_CLASS[asset.group] ?? "other",
        } });
        await api("/watchlist", { method: "POST", json: { asset_id: a.id } });
      }
      loadWatch();
    } catch (e) { setError(e instanceof Error ? e.message : "관심 종목 변경 실패"); }
  };
  const extra: Preset[] = watch.filter((w) => w.asset.provider !== "manual").map((w) => ({ group: "관심 종목", label: w.asset.name || w.asset.symbol, provider: w.asset.provider, symbol: w.asset.symbol }));
  const [days, setDays] = usePersistentState("market.days", 365);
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
      <h2>시세, 관심 종목</h2>
      <p className="muted">종목을 검색해 차트를 보고, 자주 보는 종목은 관심 종목으로. 아래 관심 종목 표에서 종목을 누르면 차트가 바뀜</p>
      <div className="toolbar">
        <AssetSearch value={asset} onPick={setAsset} quick={extra} />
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
      <WatchBoard count={watch.length} onChange={loadWatch}
        onPick={(r) => { const [provider, symbol] = String(r.key).split(/:(.+)/); setAsset({ provider, symbol, label: String(r.name), group: "관심 종목" }); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
    </section>
  );
}

type Group = { id: string; name: string; items: string[] };

/** 관심 종목 한 장 + 추천 묶음 한 번에 추가 */
function WatchBoard({ count, onChange, onPick }: { count: number; onChange: () => void; onPick: (row: Record<string, unknown>) => void }) {
  const [page, setPage] = useState<Page | null>(null);
  const [groups, setGroups] = useState<Group[]>([]);
  const [busy, setBusy] = useState("");  // 묶음 추가 중 (버튼 잠금)
  const [loading, setLoading] = useState(false);  // 시세 불러오는 중 (버튼은 그대로)
  const load = () => { setLoading(true); api<{ page: Page }>("/watchlist/onepage").then((r) => setPage(r.page)).finally(() => setLoading(false)); };
  useEffect(() => { api<Group[]>("/watchlist/groups").then(setGroups); }, []);
  useEffect(load, [count]);
  const addGroup = async (g: Group) => {
    setBusy(`${g.name} 추가 중`);
    try { await api(`/watchlist/groups/${g.id}`, { method: "POST" }); onChange(); } finally { setBusy(""); }
  };
  return (
    <div className="block">
      <div className="toolbar">
        <span className="muted">추천 묶음 추가:</span>
        {groups.map((g) => <button key={g.id} className="ghost" title={g.items.join(", ")} onClick={() => addGroup(g)} disabled={!!busy}>{g.name}</button>)}
        {(busy || loading) && <span className="muted">{busy || "시세 불러오는 중 (처음엔 종목마다 받느라 느림)"}</span>}
      </div>
      {page && <PgPage page={page} onRowClick={onPick} actions={<button className="ghost" onClick={load} disabled={loading}>새로고침</button>} />}
    </div>
  );
}
