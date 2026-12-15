import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { PRESETS as QUICK } from "../lib/presets";
import { AssetPicker } from "../components/AssetPicker";
import { LineChart } from "../components/PriceChart";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";
import { KEY_RE, useWatchAssets } from "../lib/watch";

type Kind = "fixed" | "trend" | "dual_momentum" | "momentum" | "inverse_vol";
type Strategy = {
  kind: Kind; weights?: Record<string, number>; sma_days?: number; safe?: string; risk?: string[];
  universe?: string[]; top_n?: number; lookback_months?: number; window?: number;
};
type Preset = { id: string; name: string; desc: string; rebalance: string; benchmark: string; strategy: Strategy };
type Result = {
  page: Page; start: string; end: string; record_id?: number;
  targets: { date: string; weights: Record<string, number> }[]; last_weights: Record<string, number>;
};

const KINDS: [Kind, string, string][] = [
  ["fixed", "고정 비중", "정한 비중으로 주기마다 되돌림"],
  ["trend", "고정 비중 + 추세 필터", "이동평균 아래인 자산 몫은 안전 자산으로"],
  ["dual_momentum", "듀얼 모멘텀", "위험 자산 중 수익률 1위, 0 이하면 안전 자산"],
  ["momentum", "모멘텀 상위 N", "수익률 상위 N개 균등, 하락 중인 몫은 안전 자산"],
  ["inverse_vol", "변동성 역가중", "변동성이 낮은 자산에 더 많이"],
];
const REBAL: [string, string][] = [["monthly", "매월"], ["quarterly", "분기"], ["semiannual", "반기"], ["annual", "매년"], ["none", "안 함"]];
const thisYear = new Date().getFullYear();

export default function Backtest() {
  const [mode, setMode] = useState<"portfolio" | "whatif" | "single">("portfolio");
  return (
    <section>
      <div className="row-between">
        <div>
          <h2>백테스트</h2>
          <p className="muted">과거 데이터로 전략을 검증. 전날까지의 정보로 결정하고 그날 종가에 체결 (미래 정보 사용 불가), 세금 미반영</p>
        </div>
        <div className="seg">
          <button className={mode === "portfolio" ? "on" : ""} onClick={() => setMode("portfolio")}>자산배분</button>
          <button className={mode === "whatif" ? "on" : ""} onClick={() => setMode("whatif")}>그때 샀다면</button>
          <button className={mode === "single" ? "on" : ""} onClick={() => setMode("single")}>단일 종목 이동평균</button>
        </div>
      </div>
      {mode === "portfolio" ? <PortfolioBacktest /> : mode === "whatif" ? <WhatIf /> : <SingleAsset />}
    </section>
  );
}

function PortfolioBacktest() {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [baseNames, setNames] = useState<Record<string, string>>({});
  const watch = useWatchAssets();
  const names = useMemo(() => ({ ...Object.fromEntries(watch.map((w) => [`${w.provider}:${w.symbol}`, w.label])), ...baseNames }), [watch, baseNames]);
  const [presetId, setPresetId] = useState("all_weather");
  const [title, setTitle] = useState("올웨더 (단순화)");
  const [st, setSt] = useState<Strategy>({ kind: "fixed", weights: {} });
  const [opt, setOpt] = useState({ startYear: 2007, rebalance: "annual", fee: 0.1, initial: 10_000_000, monthly: 0, base: "KRW", benchmark: "yahoo:SPY" });
  const [res, setRes] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");

  useEffect(() => {
    api<{ presets: Preset[]; names: Record<string, string> }>("/backtest/presets").then((r) => {
      setPresets(r.presets); setNames(r.names); apply(r.presets[0]);
    });
  }, []);

  const apply = (p: Preset) => {
    setPresetId(p.id); setTitle(p.name);
    setSt(JSON.parse(JSON.stringify(p.strategy)));
    setOpt((o) => ({ ...o, rebalance: p.rebalance, benchmark: p.benchmark }));
    setRes(null);
  };
  const assetKeys = useMemo(() => Object.keys(names).filter((k) => k !== "cash"), [names]);
  const label = (k: string) => names[k] ?? k;

  const run = async (save = false) => {
    setBusy(true); setError(""); setSaved("");
    try {
      const r = await api<Result>("/backtest/portfolio", { method: "POST", json: {
        name: title, strategy: st, start: `${opt.startYear}-01-01`, rebalance: opt.rebalance, fee_pct: opt.fee,
        initial: opt.initial, monthly: opt.monthly, base: opt.base, benchmark: opt.benchmark || null, save,
      } });
      setRes(r);
      if (save) setSaved("기록 메뉴의 '저장된 한 장 요약'에 저장");
    } catch (e) { setError(e instanceof Error ? e.message : "실패"); }
    finally { setBusy(false); }
  };

  return (
    <>
      <div className="block">
        <h3>1. 전략</h3>
        <div className="toolbar">
          <select value={presetId} onChange={(e) => { const p = presets.find((x) => x.id === e.target.value); if (p) apply(p); }}>
            {presets.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            <option value="custom">직접 구성</option>
          </select>
          <span className="muted">{presets.find((p) => p.id === presetId)?.desc}</span>
        </div>
        <table className="form-table">
          <tbody>
            <tr><th>이름</th><td><input value={title} onChange={(e) => setTitle(e.target.value)} /></td>
                <th>방식</th><td>
                  <select value={st.kind} onChange={(e) => { setPresetId("custom"); setSt(convert(st, e.target.value as Kind)); }}>
                    {KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
                  </select></td></tr>
          </tbody>
        </table>
        <p className="muted">{KINDS.find((k) => k[0] === st.kind)?.[2]}</p>
        <StrategyEditor st={st} setSt={(s) => { setPresetId("custom"); setSt(s); }} keys={assetKeys} label={label} />
      </div>

      <div className="block">
        <h3>2. 조건</h3>
        <table className="form-table">
          <tbody>
            <tr><th>시작 연도</th><td><input type="number" min={1995} max={thisYear - 1} value={opt.startYear} onChange={(e) => setOpt({ ...opt, startYear: +e.target.value })} /></td>
                <th>리밸런싱</th><td><select value={opt.rebalance} onChange={(e) => setOpt({ ...opt, rebalance: e.target.value })}>{REBAL.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td></tr>
            <tr><th>초기 금액 (원)</th><td><input type="number" value={opt.initial} onChange={(e) => setOpt({ ...opt, initial: +e.target.value })} /></td>
                <th>월 적립 (원)</th><td><input type="number" value={opt.monthly} onChange={(e) => setOpt({ ...opt, monthly: +e.target.value })} /></td></tr>
            <tr><th>거래 비용 (%)</th><td><input type="number" step="0.01" value={opt.fee} onChange={(e) => setOpt({ ...opt, fee: +e.target.value })} /></td>
                <th>기준 통화</th><td><select value={opt.base} onChange={(e) => setOpt({ ...opt, base: e.target.value })}><option value="KRW">원화 (환율 효과 포함)</option><option value="USD">달러</option></select></td></tr>
            <tr><th>비교 기준</th><td colSpan={3}><select value={opt.benchmark} onChange={(e) => setOpt({ ...opt, benchmark: e.target.value })}>
              <option value="">없음</option>{assetKeys.map((k) => <option key={k} value={k}>{label(k)}</option>)}</select></td></tr>
          </tbody>
        </table>
        <div className="toolbar">
          <button onClick={() => run(false)} disabled={busy}>{busy ? "계산 중 (처음엔 가격을 받느라 오래 걸림)" : "실행"}</button>
        </div>
        {error && <div className="error">{error}</div>}
      </div>

      {res && (
        <div className="block">
          <PgPage page={res.page} actions={<button className="ghost" onClick={() => run(true)} disabled={busy}>기록에 저장</button>} />
          {saved && <p className="ok">{saved}</p>}
          <WeightsTable res={res} />
        </div>
      )}
    </>
  );
}

function convert(st: Strategy, kind: Kind): Strategy {
  const keys = st.weights ? Object.keys(st.weights) : st.universe ?? st.risk ?? [];
  const safe = st.safe ?? "cash";
  if (kind === "fixed") return { kind, weights: Object.fromEntries(keys.map((k) => [k, 1 / Math.max(keys.length, 1)])) };
  if (kind === "trend") return { kind, weights: st.weights ?? Object.fromEntries(keys.map((k) => [k, 1 / Math.max(keys.length, 1)])), sma_days: 200, safe };
  if (kind === "dual_momentum") return { kind, risk: keys.slice(0, 3), safe, lookback_months: 12 };
  if (kind === "momentum") return { kind, universe: keys, top_n: Math.min(3, keys.length || 1), lookback_months: 6, safe };
  return { kind, universe: keys, window: 60 };
}

function StrategyEditor({ st, setSt, keys, label }: { st: Strategy; setSt: (s: Strategy) => void; keys: string[]; label: (k: string) => string }) {
  const [custom, setCustom] = useState("");
  const listKey: "weights" | "risk" | "universe" = st.kind === "fixed" || st.kind === "trend" ? "weights" : st.kind === "dual_momentum" ? "risk" : "universe";
  const list: string[] = listKey === "weights" ? Object.keys(st.weights ?? {}) : (st[listKey] ?? []);
  const total = listKey === "weights" ? Object.values(st.weights ?? {}).reduce((a, b) => a + b, 0) : 0;
  const options = [...new Set([...keys, ...list])];

  const setList = (next: string[], weights?: Record<string, number>) => {
    if (listKey === "weights") setSt({ ...st, weights: weights ?? Object.fromEntries(next.map((k) => [k, st.weights?.[k] ?? 0])) });
    else setSt({ ...st, [listKey]: next });
  };
  const replace = (i: number, k: string) => {
    const next = [...list]; next[i] = k;
    if (listKey === "weights") {
      const w = { ...st.weights }; const v = w[list[i]] ?? 0; delete w[list[i]]; w[k] = v; setSt({ ...st, weights: w });
    } else setList(next);
  };
  const add = (k: string) => { if (k && !list.includes(k)) setList([...list, k], listKey === "weights" ? { ...st.weights, [k]: 0 } : undefined); };

  return (
    <>
      <table className="stats">
        <thead><tr><th>{listKey === "risk" ? "위험 자산 (이 중 1위)" : "자산"}</th>{listKey === "weights" && <th className="num">비중 (%)</th>}<th></th></tr></thead>
        <tbody>
          {list.map((k, i) => (
            <tr key={k}>
              <td><select value={k} onChange={(e) => replace(i, e.target.value)}>{options.map((o) => <option key={o} value={o}>{label(o)}</option>)}</select></td>
              {listKey === "weights" && <td><input type="number" step="0.5" style={{ width: 90 }} value={+((st.weights?.[k] ?? 0) * 100).toFixed(2)}
                onChange={(e) => setSt({ ...st, weights: { ...st.weights, [k]: +e.target.value / 100 } })} /></td>}
              <td><button className="link danger" onClick={() => setList(list.filter((x) => x !== k), listKey === "weights" ? Object.fromEntries(Object.entries(st.weights ?? {}).filter(([x]) => x !== k)) : undefined)}>빼기</button></td>
            </tr>
          ))}
        </tbody>
        {listKey === "weights" && <tfoot><tr><td>합계 {total < 0.999 ? "(나머지는 현금)" : ""}</td><td className={`num ${total > 1.001 ? "up" : ""}`}>{(total * 100).toFixed(1)}</td><td /></tr></tfoot>}
      </table>
      <div className="toolbar">
        <select value="" onChange={(e) => add(e.target.value)}>
          <option value="">자산 추가</option>{keys.filter((k) => !list.includes(k)).map((k) => <option key={k} value={k}>{label(k)}</option>)}
        </select>
        <input placeholder="직접 입력 (예: yahoo:VTI, krx:360750)" value={custom} onChange={(e) => setCustom(e.target.value)} style={{ width: 260 }} />
        <button className="ghost" type="button" disabled={!/^(yahoo|krx|upbit):.+/.test(custom)} onClick={() => { add(custom.trim()); setCustom(""); }}>추가</button>
      </div>
      <table className="form-table">
        <tbody>
          <tr>
            {(st.kind === "trend" || st.kind === "dual_momentum" || st.kind === "momentum") && <>
              <th>안전 자산</th><td><select value={st.safe ?? "cash"} onChange={(e) => setSt({ ...st, safe: e.target.value })}>
                <option value="cash">현금 (수익 0)</option>{keys.map((k) => <option key={k} value={k}>{label(k)}</option>)}</select></td></>}
            {st.kind === "trend" && <><th>이동평균 (거래일)</th><td><input type="number" value={st.sma_days ?? 200} onChange={(e) => setSt({ ...st, sma_days: +e.target.value })} /></td></>}
            {(st.kind === "dual_momentum" || st.kind === "momentum") && <><th>수익률 비교 기간 (개월)</th><td><input type="number" min={1} max={24} value={st.lookback_months ?? 12} onChange={(e) => setSt({ ...st, lookback_months: +e.target.value })} /></td></>}
          </tr>
          {st.kind === "momentum" && <tr><th>상위 N</th><td><input type="number" min={1} max={list.length || 1} value={st.top_n ?? 3} onChange={(e) => setSt({ ...st, top_n: +e.target.value })} /></td></tr>}
          {st.kind === "inverse_vol" && <tr><th>변동성 기간 (거래일)</th><td><input type="number" min={20} value={st.window ?? 60} onChange={(e) => setSt({ ...st, window: +e.target.value })} /></td></tr>}
        </tbody>
      </table>
    </>
  );
}

function WeightsTable({ res }: { res: Result }) {
  const recent = res.targets.slice(-12).reverse();
  const assets = [...new Set(recent.flatMap((t) => Object.keys(t.weights)))];
  if (!recent.length) return null;
  return (
    <div className="block">
      <h3>최근 리밸런싱 목표 비중</h3>
      <p className="muted">전략이 고른 비중 (최근 12번). 합이 100% 미만이면 나머지는 현금</p>
      <div className="table-wrap"><table className="stats wide">
        <thead><tr><th>날짜</th>{assets.map((a) => <th key={a} className="num">{a}</th>)}</tr></thead>
        <tbody>{recent.map((t) => (
          <tr key={t.date}><td>{t.date}</td>{assets.map((a) => <td key={a} className="num">{t.weights[a] ? `${(t.weights[a] * 100).toFixed(1)}%` : ""}</td>)}</tr>
        ))}</tbody>
      </table></div>
    </div>
  );
}

// ---------- 그때 샀다면 ----------
const DEFAULT_WHATIF = ["yahoo:SPY", "yahoo:QQQ", "yahoo:GLD", "yahoo:TLT", "yahoo:BTC-USD"];

function WhatIf() {
  const watch = useWatchAssets();
  const [names, setNames] = useState<Record<string, string>>({});
  const [keys, setKeys] = useState<string[]>(DEFAULT_WHATIF);
  const [day, setDay] = useState("2020-03-23");
  const [amount, setAmount] = useState(10_000_000);
  const [base, setBase] = useState("KRW");
  const [custom, setCustom] = useState("");
  const [page, setPage] = useState<Page | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  useEffect(() => { api<{ names: Record<string, string> }>("/backtest/presets").then((r) => setNames(r.names)); }, []);
  const all = useMemo<Record<string, string>>(() => ({ ...names, ...Object.fromEntries(watch.map((w) => [`${w.provider}:${w.symbol}`, w.label])) }), [names, watch]);
  const label = (k: string) => all[k] ?? k;
  const run = async (save = false) => {
    setBusy(true); setError(""); setSaved("");
    try {
      const r = await api<{ page: Page }>("/backtest/whatif", { method: "POST", json: { keys, buy_date: day, amount, base, save } });
      setPage(r.page);
      if (save) setSaved("기록에 저장");
    } catch (e) { setError(e instanceof Error ? e.message : "실패"); }
    finally { setBusy(false); }
  };
  const add = (k: string) => { if (k && !keys.includes(k)) setKeys([...keys, k]); };
  return (
    <>
      <div className="block">
        <p className="muted">같은 날 같은 금액으로 각각 샀다면 지금 얼마인지. 배당 재투자, 원화 기준이면 환율 변화 포함</p>
        <table className="form-table"><tbody>
          <tr><th>매수일</th><td><input type="date" value={day} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setDay(e.target.value)} /></td>
              <th>종목별 금액</th><td><input type="number" value={amount} onChange={(e) => setAmount(+e.target.value)} /></td>
              <th>기준 통화</th><td><select value={base} onChange={(e) => setBase(e.target.value)}><option value="KRW">원화</option><option value="USD">달러</option></select></td></tr>
        </tbody></table>
        <div className="chips">
          {keys.map((k) => <span key={k} className="chip">{label(k)} <button className="link danger" onClick={() => setKeys(keys.filter((x) => x !== k))}>x</button></span>)}
        </div>
        <div className="toolbar">
          <select value="" onChange={(e) => add(e.target.value)}>
            <option value="">종목 추가</option>
            {watch.length > 0 && <optgroup label="관심 종목">{watch.map((w) => `${w.provider}:${w.symbol}`).filter((k) => !keys.includes(k)).map((k) => <option key={k} value={k}>{label(k)}</option>)}</optgroup>}
            <optgroup label="기본">{Object.keys(names).filter((k) => k !== "cash" && !keys.includes(k)).map((k) => <option key={k} value={k}>{label(k)}</option>)}</optgroup>
          </select>
          {watch.length > 0 && <button className="ghost" onClick={() => setKeys([...new Set([...keys, ...watch.map((w) => `${w.provider}:${w.symbol}`)])].slice(0, 20))}>관심 종목 전부</button>}
          <input placeholder="직접 입력 (예: yahoo:PLTR)" value={custom} onChange={(e) => setCustom(e.target.value)} style={{ width: 200 }} />
          <button className="ghost" disabled={!KEY_RE.test(custom.trim())} onClick={() => { add(custom.trim()); setCustom(""); }}>추가</button>
          <button onClick={() => run(false)} disabled={busy || !keys.length}>{busy ? "계산 중" : "실행"}</button>
        </div>
        {error && <div className="error">{error}</div>}
      </div>
      {page && <div className="block"><PgPage page={page} actions={<button className="ghost" onClick={() => run(true)} disabled={busy}>기록에 저장</button>} />{saved && <p className="ok">{saved}</p>}</div>}
    </>
  );
}

// ---------- 단일 종목 (기존) ----------
type SingleResult = {
  cagr: number; mdd: number; sharpe: number; trades: number;
  benchmark: { cagr: number; mdd: number; sharpe: number };
  equity: { date: string; strategy: number; benchmark: number }[];
};
const pct = (v: number) => `${(v * 100).toFixed(2)}%`;

function SingleAsset() {
  const [asset, setAsset] = useState(QUICK[2]);
  const [years, setYears] = useState(5);
  const [fast, setFast] = useState(20);
  const [slow, setSlow] = useState(60);
  const [res, setRes] = useState<SingleResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const lines = useMemo(() => res ? [
    { name: "전략", color: "#e5484d", points: res.equity.map((e) => ({ date: e.date, value: e.strategy })) },
    { name: "보유", color: "#94a3b8", points: res.equity.map((e) => ({ date: e.date, value: e.benchmark })) },
  ] : [], [res]);
  const run = async () => {
    setBusy(true); setError("");
    try {
      const start = new Date(Date.now() - years * 365 * 86400_000).toISOString().slice(0, 10);
      setRes(await api<SingleResult>("/backtest", { method: "POST", json: { provider: asset.provider, symbol: asset.symbol, start, strategy: "sma_cross", fast, slow } }));
    } catch (e) { setError(e instanceof Error ? e.message : "실패"); }
    finally { setBusy(false); }
  };
  return (
    <div className="block">
      <p className="muted">이동평균 교차 (단기선이 장기선 위면 보유) vs 단순 보유. 가격만 (배당 미반영)</p>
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
            <thead><tr><th></th><th>연복리</th><th>최대 낙폭</th><th>샤프</th><th>매매 횟수</th></tr></thead>
            <tbody>
              <tr><th>전략</th><td>{pct(res.cagr)}</td><td className="down">{pct(res.mdd)}</td><td>{res.sharpe.toFixed(2)}</td><td>{res.trades}</td></tr>
              <tr><th>단순 보유</th><td>{pct(res.benchmark.cagr)}</td><td className="down">{pct(res.benchmark.mdd)}</td><td>{res.benchmark.sharpe.toFixed(2)}</td><td>1</td></tr>
            </tbody>
          </table>
          <div className="panel"><LineChart series={lines} /></div>
        </>
      )}
    </div>
  );
}
