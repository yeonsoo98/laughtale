import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { PRESETS, type Preset } from "../lib/presets";
import { KEY_RE, useWatchAssets } from "../lib/watch";
import { AssetPicker } from "../components/AssetPicker";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";

export default function Forecast() {
  const watch = useWatchAssets();
  const [models, setModels] = useState<{ id: string; label: string }[]>([]);
  const [asset, setAsset] = useState<Preset>(PRESETS[2]);
  const [custom, setCustom] = useState("");
  const [opt, setOpt] = useState({ model: "logistic", horizon: 21, step: 63, threshold: 50, safe: "cash", use_market: true });
  const [page, setPage] = useState<Page | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  useEffect(() => { api<{ id: string; label: string }[]>("/forecast/models").then(setModels); }, []);
  const key = custom.trim() && KEY_RE.test(custom.trim()) ? custom.trim() : `${asset.provider}:${asset.symbol}`;

  const run = async (save = false) => {
    setBusy(true); setError(""); setSaved("");
    try {
      const r = await api<{ page: Page }>("/forecast/walkforward", { method: "POST", json: {
        key, model: opt.model, horizon: opt.horizon, step: opt.step, threshold: opt.threshold / 100, safe: opt.safe, use_market: opt.use_market, save,
      } });
      setPage(r.page);
      if (save) setSaved("기록에 저장");
    } catch (e) { setError(e instanceof Error ? e.message : "실패"); }
    finally { setBusy(false); }
  };

  return (
    <section>
      <h2>예측 검증</h2>
      <p className="muted">가격 패턴으로 다음 기간 오를지 맞히는 모델을, 과거를 걸어가며(워크포워드) 표본 밖에서만 채점. 기준선(다수 쪽 찍기, 12개월 추세)보다 나은지와 우연일 확률을 먼저 봄</p>
      <div className="toolbar">
        <AssetPicker value={asset} onChange={(p) => { setAsset(p); setCustom(""); }} extra={watch} />
        <input placeholder="직접 입력 (예: yahoo:NVDA)" value={custom} onChange={(e) => setCustom(e.target.value)} style={{ width: 200 }} />
      </div>
      <table className="form-table"><tbody>
        <tr><th>모델</th><td><select value={opt.model} onChange={(e) => setOpt({ ...opt, model: e.target.value })}>{models.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}</select></td>
            <th>예측 기간 (거래일)</th><td><select value={opt.horizon} onChange={(e) => setOpt({ ...opt, horizon: +e.target.value })}><option value={5}>5 (1주)</option><option value={21}>21 (1개월)</option><option value={63}>63 (3개월)</option></select></td>
            <th>재학습 간격 (거래일)</th><td><input type="number" min={5} max={252} value={opt.step} onChange={(e) => setOpt({ ...opt, step: +e.target.value })} /></td></tr>
        <tr><th>보유 기준 상승 확률 (%)</th><td><input type="number" min={30} max={80} value={opt.threshold} onChange={(e) => setOpt({ ...opt, threshold: +e.target.value })} /></td>
            <th>신호 없을 때</th><td><select value={opt.safe} onChange={(e) => setOpt({ ...opt, safe: e.target.value })}><option value="cash">현금</option><option value="yahoo:SHY">미 단기국채 (SHY)</option><option value="yahoo:IEF">미 중기국채 (IEF)</option></select></td>
            <th>시장 피처</th><td><label><input type="checkbox" checked={opt.use_market} onChange={(e) => setOpt({ ...opt, use_market: e.target.checked })} /> 시장 지수 추세 포함</label></td></tr>
      </tbody></table>
      <div className="toolbar"><button onClick={() => run(false)} disabled={busy}>{busy ? "검증 중 (수십 초 걸림)" : "검증 실행"}</button></div>
      {error && <div className="error">{error}</div>}
      {page && <div className="block"><PgPage page={page} actions={<button className="ghost" onClick={() => run(true)} disabled={busy}>기록에 저장</button>} />{saved && <p className="ok">{saved}</p>}</div>}
    </section>
  );
}
