import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { api } from "../lib/api";

type Account = { id: number; name: string; broker: string; account_type: string; base_currency: string };
type Asset = { id: number; provider: string; symbol: string; name: string; asset_class: string; market: string; currency: string };
type Instrument = { symbol: string; name: string; asset_class: string; market: string; currency: string; provider: string };
type Tx = { id: number; account_id: number; account: string; asset: Asset; trade_date: string; kind: string; quantity: number; price: number; amount: number; fee: number; tax: number; fx_rate: number; memo: string };

export const ACCOUNT_TYPES: [string, string][] = [
  ["general", "일반"], ["isa", "ISA"], ["irp", "IRP"], ["pension_savings", "연금저축"], ["crypto", "코인 거래소"], ["other", "기타"],
];
const BROKERS: [string, string][] = [["toss", "토스증권"], ["kis", "한국투자"], ["kiwoom", "키움"], ["upbit", "업비트"], ["bank", "은행"], ["manual", "기타"]];
const KINDS: [string, string][] = [["buy", "매수"], ["sell", "매도"], ["dividend", "배당"], ["interest", "이자"], ["price", "평가가 갱신"]];
const CLASSES: [string, string][] = [
  ["equity", "주식"], ["etf", "ETF"], ["crypto", "코인"], ["bond", "채권"], ["gold", "금"], ["commodity", "원자재"],
  ["cash", "현금, 예금"], ["fund", "펀드"], ["other", "기타"],
];
const label = (list: [string, string][], v: string) => list.find((x) => x[0] === v)?.[1] ?? v;
const today = () => new Date().toISOString().slice(0, 10);
const num = (v: number) => v.toLocaleString("ko-KR", { maximumFractionDigits: 8 });

export default function Portfolio() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [txs, setTxs] = useState<Tx[]>([]);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState<Tx | null>(null);
  const formRef = useRef<HTMLDivElement>(null);
  const startEdit = (t: Tx) => { setEditing(t); setTimeout(() => formRef.current?.scrollIntoView({ behavior: "smooth" }), 0); };
  const reload = () => {
    api<Account[]>("/accounts").then(setAccounts).catch((e) => setError(e.message));
    api<Tx[]>("/transactions").then(setTxs).catch((e) => setError(e.message));
  };
  useEffect(reload, []);

  return (
    <section>
      <h2>포트폴리오</h2>
      <p className="muted">계좌를 만들고 거래를 입력하면 요약 화면이 자동으로 계산됨. 증권사 API 연동은 개인 서버에서 연결 예정</p>
      {error && <div className="error">{error}</div>}
      <Accounts accounts={accounts} onChange={reload} onError={setError} />
      {accounts.length > 0 && (
        <div ref={formRef}>
          <AddTx key={editing?.id ?? "new"} accounts={accounts} editing={editing}
                 onAdded={() => { setEditing(null); reload(); }} onCancel={() => setEditing(null)} />
        </div>
      )}
      {accounts.length > 0 && <CsvImport onDone={reload} />}
      <TxTable txs={txs} onChange={reload} onError={setError} onEdit={startEdit} />
    </section>
  );
}

function Accounts({ accounts, onChange, onError }: { accounts: Account[]; onChange: () => void; onError: (s: string) => void }) {
  const [name, setName] = useState("");
  const [broker, setBroker] = useState("toss");
  const [type, setType] = useState("general");
  const add = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api("/accounts", { method: "POST", json: { name, broker, account_type: type } });
      setName(""); onChange();
    } catch (err) { onError(err instanceof Error ? err.message : "실패"); }
  };
  const [edit, setEdit] = useState<Account | null>(null);
  const saveEdit = async () => {
    if (!edit) return;
    try {
      await api(`/accounts/${edit.id}`, { method: "PATCH", json: { name: edit.name, broker: edit.broker, account_type: edit.account_type, base_currency: edit.base_currency } });
      setEdit(null); onChange();
    } catch (err) { onError(err instanceof Error ? err.message : "실패"); }
  };
  const remove = async (a: Account) => {
    if (!window.confirm(`'${a.name}' 계좌와 그 거래를 모두 지울까요?`)) return;
    await api(`/accounts/${a.id}`, { method: "DELETE" }).catch((e) => onError(e.message));
    onChange();
  };
  return (
    <div className="block">
      <h3>1. 계좌</h3>
      {accounts.length > 0 && (
        <table className="stats">
          <thead><tr><th>이름</th><th>증권사</th><th>유형</th><th></th></tr></thead>
          <tbody>{accounts.map((a) => edit?.id === a.id ? (
            <tr key={a.id}>
              <td><input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} style={{ width: 140 }} /></td>
              <td><select value={edit.broker} onChange={(e) => setEdit({ ...edit, broker: e.target.value })}>{BROKERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td>
              <td><select value={edit.account_type} onChange={(e) => setEdit({ ...edit, account_type: e.target.value })}>{ACCOUNT_TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td>
              <td><button className="link" onClick={saveEdit}>저장</button> <button className="link" onClick={() => setEdit(null)}>취소</button></td>
            </tr>
          ) : (
            <tr key={a.id}><td>{a.name}</td><td>{label(BROKERS, a.broker)}</td><td>{label(ACCOUNT_TYPES, a.account_type)}</td>
              <td><button className="link" onClick={() => setEdit(a)}>수정</button> <button className="link danger" onClick={() => remove(a)}>삭제</button></td></tr>
          ))}</tbody>
        </table>
      )}
      <form className="toolbar" onSubmit={add}>
        <input placeholder="계좌 이름 (예: 토스 일반)" value={name} onChange={(e) => setName(e.target.value)} style={{ width: 200 }} />
        <select value={broker} onChange={(e) => setBroker(e.target.value)}>
          {BROKERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <select value={type} onChange={(e) => setType(e.target.value)}>
          {ACCOUNT_TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <button disabled={!name.trim()}>계좌 추가</button>
      </form>
    </div>
  );
}

function AssetSearch({ onPick }: { onPick: (a: Asset) => void }) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Instrument[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [manual, setManual] = useState({ name: "", cls: "cash", currency: "KRW" });

  const search = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setMsg("");
    try {
      const r = await api<Instrument[]>(`/assets/search?q=${encodeURIComponent(q)}`);
      setResults(r);
      if (!r.length) setMsg("결과 없음. 미국은 티커(SPY), 국내는 종목코드 6자리나 ETF 이름, 코인은 한글 이름으로");
    } catch (err) { setMsg(err instanceof Error ? err.message : "검색 실패"); }
    finally { setBusy(false); }
  };
  const pick = async (i: Instrument) => {
    let name = i.name;
    if (i.provider === "krx" && i.name === i.symbol) name = window.prompt("종목 이름 (목록에 없는 코드)", i.symbol) || i.symbol;
    const a = await api<Asset>("/assets", { method: "POST", json: { provider: i.provider, symbol: i.symbol, name, asset_class: i.asset_class, market: i.market, currency: i.currency } });
    onPick(a); setResults([]); setQ("");
  };
  const addManual = async () => {
    const a = await api<Asset>("/assets", { method: "POST", json: { provider: "manual", symbol: `manual:${manual.name}`, name: manual.name, asset_class: manual.cls, currency: manual.currency } });
    onPick(a);
  };
  return (
    <div className="asset-search">
      <form className="toolbar" onSubmit={search}>
        <input placeholder="종목 검색 (SPY, KODEX 200, 005930, 비트코인)" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 300 }} />
        <button disabled={busy || !q.trim()}>{busy ? "검색 중" : "검색"}</button>
      </form>
      {msg && <p className="muted">{msg}</p>}
      {results.length > 0 && (
        <table className="stats pick">
          <thead><tr><th>종목</th><th>코드</th><th>구분</th><th>통화</th><th>출처</th></tr></thead>
          <tbody>{results.map((r) => (
            <tr key={r.provider + r.symbol} onClick={() => pick(r)} className="clickable">
              <td>{r.name}</td><td>{r.symbol}</td><td>{label(CLASSES, r.asset_class)}</td><td>{r.currency}</td><td className="muted">{r.provider}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      <details className="manual">
        <summary>시세 없는 자산 직접 등록 (예금, 장외채권, 펀드 등)</summary>
        <div className="toolbar">
          <input placeholder="이름 (예: 정기예금 3.5%)" value={manual.name} onChange={(e) => setManual({ ...manual, name: e.target.value })} style={{ width: 200 }} />
          <select value={manual.cls} onChange={(e) => setManual({ ...manual, cls: e.target.value })}>{CLASSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <select value={manual.currency} onChange={(e) => setManual({ ...manual, currency: e.target.value })}>{["KRW", "USD", "JPY", "EUR"].map((c) => <option key={c}>{c}</option>)}</select>
          <button type="button" disabled={!manual.name.trim()} onClick={addManual}>등록</button>
        </div>
      </details>
    </div>
  );
}

function AddTx({ accounts, onAdded, editing, onCancel }: { accounts: Account[]; onAdded: () => void; editing: Tx | null; onCancel: () => void }) {
  const [asset, setAsset] = useState<Asset | null>(editing?.asset ?? null);
  const s = (v: number) => (v ? String(v) : "");
  const [f, setF] = useState(editing ? {
    account_id: editing.account_id, trade_date: editing.trade_date, kind: editing.kind, quantity: s(editing.quantity), price: s(editing.price),
    amount: s(editing.amount), fee: s(editing.fee), tax: s(editing.tax), fx_rate: editing.asset.currency === "KRW" ? "" : String(editing.fx_rate), memo: editing.memo,
  } : { account_id: accounts[0].id, trade_date: today(), kind: "buy", quantity: "", price: "", amount: "", fee: "", tax: "", fx_rate: "", memo: "" });
  const [error, setError] = useState("");
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const foreign = asset && asset.currency !== "KRW";
  const income = f.kind === "dividend" || f.kind === "interest";
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!asset) return;
    setError("");
    const n = (s: string) => (s === "" ? 0 : Number(s));
    try {
      await api(editing ? `/transactions/${editing.id}` : "/transactions", { method: editing ? "PUT" : "POST", json: {
        account_id: Number(f.account_id), asset_id: asset.id, trade_date: f.trade_date, kind: f.kind,
        quantity: n(f.quantity), price: n(f.price), amount: n(f.amount), fee: n(f.fee), tax: n(f.tax),
        fx_rate: f.fx_rate === "" ? null : Number(f.fx_rate), memo: f.memo,
      } });
      setF({ ...f, quantity: "", price: "", amount: "", fee: "", tax: "", fx_rate: "", memo: "" });
      onAdded();
    } catch (err) { setError(err instanceof Error ? err.message : "실패"); }
  };
  return (
    <div className="block">
      <h3>{editing ? `거래 수정 (${editing.trade_date} ${editing.asset.name})` : "2. 거래 입력"}</h3>
      {!asset ? <AssetSearch onPick={setAsset} /> : (
        <form onSubmit={submit}>
          <p className="picked">종목: <b>{asset.name}</b> <span className="muted">{asset.symbol}, {asset.currency}</span> <button type="button" className="link" onClick={() => setAsset(null)}>바꾸기</button></p>
          <table className="form-table">
            <tbody>
              <tr><th>계좌</th><td><select value={f.account_id} onChange={set("account_id")}>{accounts.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></td>
                  <th>날짜</th><td><input type="date" value={f.trade_date} onChange={set("trade_date")} /></td></tr>
              <tr><th>종류</th><td><select value={f.kind} onChange={set("kind")}>{KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td>
                  <th>수량</th><td><input type="number" step="any" value={f.quantity} onChange={set("quantity")} disabled={income || f.kind === "price"} /></td></tr>
              <tr><th>단가 ({asset.currency})</th><td><input type="number" step="any" value={f.price} onChange={set("price")} disabled={income} /></td>
                  <th>배당, 이자 총액 ({asset.currency})</th><td><input type="number" step="any" value={f.amount} onChange={set("amount")} disabled={!income} /></td></tr>
              <tr><th>수수료</th><td><input type="number" step="any" value={f.fee} onChange={set("fee")} /></td>
                  <th>세금</th><td><input type="number" step="any" value={f.tax} onChange={set("tax")} /></td></tr>
              {foreign && <tr><th>환율 (원)</th><td colSpan={3}><input type="number" step="any" placeholder={editing ? "비우면 날짜, 종목이 같을 때 기존 환율 유지" : "비우면 거래일 환율 자동"} value={f.fx_rate} onChange={set("fx_rate")} /></td></tr>}
              <tr><th>메모</th><td colSpan={3}><input value={f.memo} onChange={set("memo")} style={{ width: "100%" }} /></td></tr>
            </tbody>
          </table>
          {error && <div className="error">{error}</div>}
          <div className="toolbar">
            <button>{editing ? "수정 저장" : "거래 저장"}</button>
            {editing && <button type="button" className="ghost" onClick={onCancel}>취소</button>}
          </div>
        </form>
      )}
    </div>
  );
}

function CsvImport({ onDone }: { onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<{ rows: number; errors: { line: number; error: string }[]; saved: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const download = async () => {
    const t = await api<{ template: string }>("/transactions/csv-template");
    const url = URL.createObjectURL(new Blob(["﻿" + t.template], { type: "text/csv" }));
    const a = document.createElement("a"); a.href = url; a.download = "laughtale_거래_양식.csv"; a.click(); URL.revokeObjectURL(url);
  };
  const send = async (dry: boolean) => {
    if (!file) return;
    setBusy(true);
    const fd = new FormData(); fd.append("file", file);
    try {
      const r = await api<typeof result>(`/transactions/import?dry_run=${dry}`, { method: "POST", body: fd });
      setResult(r);
      if (r && r.saved) onDone();
    } finally { setBusy(false); }
  };
  return (
    <details className="block">
      <summary><h3 style={{ display: "inline" }}>3. CSV로 한 번에 올리기</h3></summary>
      <p className="muted">양식을 받아 채운 뒤 올리기. 먼저 확인하고, 문제가 없을 때만 저장 (한 줄이라도 틀리면 전부 취소)</p>
      <div className="toolbar">
        <button type="button" className="ghost" onClick={download}>양식 받기</button>
        <input type="file" accept=".csv,text/csv" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); }} />
        <button type="button" disabled={!file || busy} onClick={() => send(true)}>확인</button>
        <button type="button" disabled={!file || busy || !result || result.errors.length > 0 || result.saved} onClick={() => send(false)}>저장</button>
      </div>
      {result && (result.errors.length ? (
        <table className="stats"><thead><tr><th>줄</th><th>문제</th></tr></thead>
          <tbody>{result.errors.map((e, i) => <tr key={i}><td>{e.line || "전체"}</td><td>{e.error}</td></tr>)}</tbody></table>
      ) : <p className="ok">{result.rows}건 {result.saved ? "저장 완료" : "확인 완료, 저장 가능"}</p>)}
    </details>
  );
}

function TxTable({ txs, onChange, onError, onEdit }: { txs: Tx[]; onChange: () => void; onError: (s: string) => void; onEdit: (t: Tx) => void }) {
  const [acc, setAcc] = useState("");
  const accounts = useMemo(() => [...new Set(txs.map((t) => t.account))], [txs]);
  const shown = txs.filter((t) => !acc || t.account === acc);
  const remove = async (t: Tx) => {
    if (!window.confirm(`${t.trade_date} ${t.asset.name} ${label(KINDS, t.kind)} 거래를 지울까요?`)) return;
    await api(`/transactions/${t.id}`, { method: "DELETE" }).catch((e) => onError(e.message));
    onChange();
  };
  if (!txs.length) return null;
  return (
    <div className="block">
      <h3>거래 원장 <span className="muted">({txs.length}건)</span></h3>
      <div className="toolbar">
        <select value={acc} onChange={(e) => setAcc(e.target.value)}><option value="">전체 계좌</option>{accounts.map((a) => <option key={a}>{a}</option>)}</select>
      </div>
      <div className="table-wrap">
        <table className="stats wide">
          <thead><tr><th>날짜</th><th>계좌</th><th>종목</th><th>종류</th><th className="num">수량</th><th className="num">단가</th><th className="num">금액</th><th className="num">환율</th><th>메모</th><th></th></tr></thead>
          <tbody>{shown.map((t) => (
            <tr key={t.id}>
              <td>{t.trade_date}</td><td>{t.account}</td><td className="wrap">{t.asset.name}</td>
              <td className={t.kind === "buy" ? "up" : t.kind === "sell" ? "down" : ""}>{label(KINDS, t.kind)}</td>
              <td className="num">{t.quantity ? num(t.quantity) : ""}</td>
              <td className="num">{t.price ? `${num(t.price)} ${t.asset.currency}` : ""}</td>
              <td className="num">{t.kind === "dividend" || t.kind === "interest" ? `${num(t.amount)} ${t.asset.currency}` : t.quantity ? num(t.quantity * t.price) : ""}</td>
              <td className="num muted">{t.asset.currency === "KRW" ? "" : num(t.fx_rate)}</td>
              <td className="muted wrap">{t.memo}</td>
              <td className="nowrap"><button className="link" onClick={() => onEdit(t)}>수정</button> <button className="link danger" onClick={() => remove(t)}>삭제</button></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}
