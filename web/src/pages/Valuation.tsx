import { useEffect, useState } from "react";
import { AssetSearch } from "../components/AssetSearch";
import { EasyValue } from "../components/EasyValue";
import { usePersistentState } from "../lib/persist";
import { useSearchParams } from "react-router-dom";
import type { Preset } from "../lib/presets";

const QUICK: Preset[] = [
  { group: "많이 찾는 회사", label: "삼성전자", provider: "krx", symbol: "005930" }, { group: "많이 찾는 회사", label: "애플", provider: "yahoo", symbol: "AAPL" },
  { group: "많이 찾는 회사", label: "엔비디아", provider: "yahoo", symbol: "NVDA" }, { group: "많이 찾는 회사", label: "마이크로소프트", provider: "yahoo", symbol: "MSFT" },
  { group: "많이 찾는 회사", label: "코카콜라", provider: "yahoo", symbol: "KO" },
];

export default function Valuation() {
  const [asset, setAsset] = usePersistentState<Preset | null>("easy.asset", null);
  const [params] = useSearchParams();
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const [provider, symbol] = (params.get("k") ?? "").split(":");
    if (provider && symbol) setAsset({ group: "", provider, symbol, label: params.get("n") || symbol });
    setReady(true);
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <section>
      <h2>적정주가 확인</h2>
      <p className="muted">사고 싶은 회사의 지금 가격이 평소보다 비싼지 확인</p>
      <div className="card" style={{ marginTop: 18 }}>
        <AssetSearch value={asset} quick={QUICK} onPick={setAsset} width={420} placeholder="회사 이름 (예: 삼성전자, 애플)" />
        <div className="chips">{QUICK.map((q) => <button key={q.symbol} type="button" className={`chip-btn${asset?.symbol === q.symbol ? " on" : ""}`} onClick={() => setAsset(q)}>{q.label}</button>)}</div>
        {ready && asset ? <EasyValue provider={asset.provider} symbol={asset.symbol} name={asset.label} /> : <p className="muted">회사를 고르면 바로 계산</p>}
      </div>
    </section>
  );
}
