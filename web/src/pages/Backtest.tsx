import { useMemo, useState } from "react";
import { api } from "../lib/api";
import { PRESETS } from "../lib/presets";
import { AssetPicker } from "../components/AssetPicker";
import { LineChart } from "../components/PriceChart";

type Result = {
  cagr: number; mdd: number; sharpe: number; trades: number;
  benchmark: { cagr: number; mdd: number; sharpe: number };
  equity: { date: string; strategy: number; benchmark: number }[];
};

const pct = (v: number) => `${(v * 100).toFixed(2)}%`;

export default function Backtest() {
  const [asset, setAsset] = useState(PRESETS[2]);
  const [years, setYears] = useState(5);
  const [fast, setFast] = useState(20);
  const [slow, setSlow] = useState(60);
  const [res, setRes] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const lines = useMemo(() => res ? [
    { name: "전략", color: "#e5484d", points: res.equity.map((e) => ({ date: e.date, value: e.strategy })) },
    { name: "보유", color: "#94a3b8", points: res.equity.map((e) => ({ date: e.date, value: e.benchmark })) },
  ] : [], [res]);

  const run = async () => {
    setBusy(true);
    setError("");
    try {
      const start = new Date(Date.now() - years * 365 * 86400_000).toISOString().slice(0, 10);
      setRes(await api<Result>("/backtest", {
        method: "POST", json: { provider: asset.provider, symbol: asset.symbol, start, strategy: "sma_cross", fast, slow },
      }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "실패");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section>
      <h2>백테스트</h2>
      <p className="muted">이동평균 교차 전략 (단기선이 장기선 위면 보유) vs 단순 보유</p>
      <div className="toolbar">
        <AssetPicker value={asset} onChange={setAsset} />
        <label>기간(년) <input type="number" min={1} max={20} value={years} onChange={(e) => setYears(+e.target.value)} /></label>
        <label>단기 <input type="number" min={2} value={fast} onChange={(e) => setFast(+e.target.value)} /></label>
        <label>장기 <input type="number" min={3} value={slow} onChange={(e) => setSlow(+e.target.value)} /></label>
        <button onClick={run} disabled={busy || fast >= slow}>{busy ? "계산 중" : "실행"}</button>
      </div>
      {error && <div className="error">{error}</div>}
      {res && (
        <>
          <table className="stats">
            <thead><tr><th></th><th>연복리(CAGR)</th><th>최대낙폭(MDD)</th><th>샤프</th><th>매매 횟수</th></tr></thead>
            <tbody>
              <tr><th>전략</th><td>{pct(res.cagr)}</td><td className="down">{pct(res.mdd)}</td><td>{res.sharpe.toFixed(2)}</td><td>{res.trades}</td></tr>
              <tr><th>단순 보유</th><td>{pct(res.benchmark.cagr)}</td><td className="down">{pct(res.benchmark.mdd)}</td><td>{res.benchmark.sharpe.toFixed(2)}</td><td>1</td></tr>
            </tbody>
          </table>
          <div className="panel">
            <LineChart series={lines} />
          </div>
        </>
      )}
    </section>
  );
}
