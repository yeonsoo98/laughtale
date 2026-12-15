import { useState } from "react";
import { api } from "../lib/api";
import { PRESETS, type Preset } from "../lib/presets";
import { useWatchAssets } from "../lib/watch";
import { AssetSearch, keyOf } from "../components/AssetSearch";
import { Th } from "../components/Label";
import { usePersistentState } from "../lib/persist";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";

type Assump = { discount_rate: number; terminal_growth: number; growth: number; years: number; high_years: number; fcf_base: number | null; fcf_base_note: string };
type Result = { page: Page; assumptions: Assump; currency: string; key: string };

const STOCK = (p: Preset) => {
  if (p.asset_class) return p.asset_class === "equity" && p.provider !== "upbit";
  return p.provider === "krx" ? /^\d{6}$/.test(p.symbol) && p.group !== "금" : p.provider === "yahoo" && !/[=^]/.test(p.symbol) && !/-USD$/.test(p.symbol);
};
const pct = (v: number) => +(v * 100).toFixed(2);

export default function Valuation() {
  const watch = useWatchAssets().filter(STOCK);
  const [asset, setAsset] = usePersistentState<Preset>("valuation.asset", PRESETS[0]);
  const [res, setRes] = useState<Result | null>(null);
  const [form, setForm] = useState<{ discount: string; terminal: string; growth: string; years: string; high: string }>({ discount: "", terminal: "", growth: "", years: "10", high: "5" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  const [cmp, setCmp] = useState<Page | null>(null);

  const key = keyOf(asset);
  const stock = STOCK(asset);
  const run = async (opts: { reset?: boolean; save?: boolean } = {}) => {
    setBusy(true); setError(""); setSaved("");
    const num = (s: string) => (s.trim() === "" ? null : +s / 100);
    try {
      const body = opts.reset ? { key } : {
        key, discount_rate: num(form.discount), terminal_growth: num(form.terminal), growth: num(form.growth),
        years: +form.years || 10, high_years: +form.high || 5, save: !!opts.save,
      };
      const r = await api<Result>("/valuation/analyze", { method: "POST", json: body });
      setRes(r);
      const a = r.assumptions;
      setForm({ discount: String(pct(a.discount_rate)), terminal: String(pct(a.terminal_growth)), growth: String(pct(a.growth)), years: String(a.years), high: String(a.high_years) });
      if (opts.save) setSaved("기록에 저장");
    } catch (e) { setError(e instanceof Error ? e.message : "실패"); }
    finally { setBusy(false); }
  };
  const compare = async () => {
    setBusy(true); setError("");
    try {
      const keys = watch.map((w) => `${w.provider}:${w.symbol}`).slice(0, 10);
      setCmp((await api<{ page: Page }>("/valuation/compare", { method: "POST", json: { keys } })).page);
    } catch (e) { setError(e instanceof Error ? e.message : "실패"); }
    finally { setBusy(false); }
  };

  return (
    <section>
      <h2>가치평가</h2>
      <p className="muted">재무(미국 SEC, 국내 DART 또는 Yahoo)와 주가로 지금 가격 수준을 봄. DCF 는 가정에 따라 크게 달라지는 참고값</p>
      <div className="toolbar">
        <AssetSearch value={asset} onPick={(p) => { setAsset(p); setRes(null); }} quick={watch} placeholder="회사 이름이나 코드 (예: 애플, 삼성전자)" />
        <button onClick={() => run({ reset: true })} disabled={busy || !stock}>{busy ? "계산 중 (처음엔 재무를 받느라 느림)" : "분석"}</button>
        {watch.length >= 2 && <button className="ghost" onClick={compare} disabled={busy}>관심 종목 비교</button>}
      </div>
      {!stock && <p className="hint">가치평가는 개별 주식만 (ETF, 코인, 지수는 재무제표가 없음)</p>}
      {error && <div className="error">{error}</div>}
      {res && (
        <div className="block">
          <h3>DCF 가정 (바꾸고 다시 계산)</h3>
          <table className="form-table"><tbody>
            <tr><Th>할인율 (%)</Th><td><input type="number" step="0.5" value={form.discount} onChange={(e) => setForm({ ...form, discount: e.target.value })} /></td>
                <Th>초기 성장률 (%)</Th><td><input type="number" step="0.5" value={form.growth} onChange={(e) => setForm({ ...form, growth: e.target.value })} /></td>
                <Th>영구성장률 (%)</Th><td><input type="number" step="0.5" value={form.terminal} onChange={(e) => setForm({ ...form, terminal: e.target.value })} /></td></tr>
            <tr><Th>예측 기간 (년)</Th><td><input type="number" min={3} max={20} value={form.years} onChange={(e) => setForm({ ...form, years: e.target.value })} /></td>
                <Th>고성장 기간 (년)</Th><td><input type="number" min={1} max={20} value={form.high} onChange={(e) => setForm({ ...form, high: e.target.value })} /></td>
                <Th>기준 FCF</Th><td className="muted">{res.assumptions.fcf_base_note}</td></tr>
          </tbody></table>
          <div className="toolbar"><button onClick={() => run()} disabled={busy}>다시 계산</button><button className="ghost" onClick={() => run({ reset: true })} disabled={busy}>기본값으로</button></div>
          <PgPage page={res.page} actions={<button className="ghost" onClick={() => run({ save: true })} disabled={busy}>기록에 저장</button>} />
          {saved && <p className="ok">{saved}</p>}
        </div>
      )}
      {cmp && <div className="block"><PgPage page={cmp} /></div>}
    </section>
  );
}
