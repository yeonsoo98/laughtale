import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AmountInput } from "../components/AmountInput";
import { PublicPage } from "../components/PublicPage";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { daysAgo } from "../lib/date";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";

type Option = { key: string; name: string };
const DEFAULT = { keys: ["yahoo:SPY", "yahoo:QQQ", "yahoo:GLD", "krx:005930", "yahoo:BTC-USD"], day: "2020-03-23", amount: 1_000_000 };
const DAYS: [string, string][] = [["2020-03-23", "코로나 저점"], ["2021-11-19", "2021년 고점 무렵"], ["2022-10-14", "2022년 저점 무렵"]];
const MAX = 5;

/** 가입 없이 해보는 '그때 샀다면'. 조건이 주소에 담겨 그대로 공유 가능 */
export default function Try() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const [options, setOptions] = useState<Option[]>([]);
  const [keys, setKeys] = useState<string[]>(() => params.get("k")?.split(",").filter(Boolean).slice(0, MAX) ?? DEFAULT.keys);
  const [day, setDay] = useState(params.get("d") ?? DEFAULT.day);
  const [amount, setAmount] = useState(Number(params.get("a")) || DEFAULT.amount);
  const [page, setPage] = useState<Page | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const started = useRef(false);

  const run = async () => {
    setBusy(true); setError(""); setCopied(false);
    setParams({ d: day, a: String(amount), k: keys.join(",") }, { replace: true });
    try {
      setPage((await api<{ page: Page }>("/public/whatif", { method: "POST", json: { keys, buy_date: day, amount } })).page);
    } catch (e) { setPage(null); setError(e instanceof Error ? e.message : "계산 실패"); } finally { setBusy(false); }
  };
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    api<Option[]>("/public/whatif/options").then(setOptions).catch((e) => setError(e.message));
    if (params.has("d")) run();  // 공유받은 주소면 바로 결과
  });
  const name = (k: string) => options.find((o) => o.key === k)?.name ?? k.split(":")[1] ?? k;
  const share = async () => {
    try { await navigator.clipboard.writeText(window.location.href); setCopied(true); } catch { setError("복사 실패, 주소창의 주소를 직접 복사"); }
  };

  return (
    <PublicPage wide>
      <h1>그때 샀다면 지금 얼마일까</h1>
      <p className="intro-lead">날짜와 금액을 고르면 종목별로 지금 가치를 계산. 원화 기준, 환율 변화 포함, 세금과 수수료 제외</p>
      <table className="form-table"><tbody>
        <tr><th>산 날</th><td>
          <input type="date" aria-label="산 날" value={day} min="2000-01-01" max={daysAgo(1)} onChange={(e) => setDay(e.target.value)} />
          <span className="chips">{DAYS.map(([d, l]) => <button key={d} type="button" className="chip-btn" onClick={() => setDay(d)}>{l}</button>)}</span>
        </td></tr>
        <tr><th>종목마다 산 금액</th><td><AmountInput value={amount} onChange={setAmount} /></td></tr>
        <tr><th>종목 ({keys.length}/{MAX})</th><td>
          <div className="chips">{keys.map((k) => (
            <span key={k} className="chip">{name(k)} <button type="button" className="link danger" aria-label={`${name(k)} 빼기`} onClick={() => setKeys(keys.filter((x) => x !== k))}>x</button></span>
          ))}</div>
          <select value="" aria-label="종목 추가" disabled={keys.length >= MAX} onChange={(e) => e.target.value && setKeys([...keys, e.target.value])}>
            <option value="">{keys.length >= MAX ? `${MAX}개까지 고를 수 있음` : "종목 추가"}</option>
            {options.filter((o) => !keys.includes(o.key)).map((o) => <option key={o.key} value={o.key}>{o.name}</option>)}
          </select>
        </td></tr>
      </tbody></table>
      <div className="toolbar">
        <button onClick={run} disabled={busy || !keys.length || !day || amount < 10_000}>{busy ? "계산 중" : "계산하기"}</button>
        {page && <button className="ghost" onClick={share}>{copied ? "주소 복사됨" : "결과 주소 복사"}</button>}
        {amount < 10_000 && <span className="muted">1만원부터</span>}
      </div>
      {error && <div className="error">{error}</div>}
      {page && (
        <div className="block">
          <PgPage page={page} />
          {!user && <p className="try-next">내가 실제로 산 종목과 계좌로 보려면 <Link to="/signup">가입</Link>. 원하는 종목을 검색해 담고 결과를 기록으로 저장 가능</p>}
        </div>
      )}
    </PublicPage>
  );
}
