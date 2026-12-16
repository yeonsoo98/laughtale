import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { usePersistentState } from "../lib/persist";
import { AssetSearch } from "../components/AssetSearch";
import { wonCompact, usdCompact } from "../poneglyph/format";
import { Mono } from "../components/Icon";
import { EasyValue } from "../components/EasyValue";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";
import { help } from "../lib/glossary";
import { Analysis } from "../components/Analysis";
import { eps, price, sp, tone } from "../lib/num";

type Quarter = { quarter: string; actual: number; estimate: number | null; surprise: number | null; method: string };
type Calc = { quarters: Quarter[]; method: string[]; eps_fwd_label: string; analysts: number | null; yahoo: string | null; at: string | null; issue: string; base_is_user?: boolean };
type Row = {
  id: number; key: string; provider: string; symbol: string; name: string; currency: string; memo: string; target_per: number | null; note?: string;
  price?: number; change?: number; change_pct?: number; open?: number; high?: number; low?: number; volume?: number; value?: number;
  m1?: number | null; ytd?: number | null; from_high?: number | null; market_cap?: number | null;
  eps_ttm?: number | null; per?: number | null; ev_ebitda?: number | null; eps_fwd?: number | null; base_per?: number | null; fair?: number | null; upside?: number | null; calc?: Calc | null;
};
type Board = { groups: { name: string; count: number }[]; group: string | null; rows: Row[] };

const COLS: { key: string; label: string; def: boolean }[] = [
  { key: "volume", label: "거래량", def: false }, { key: "value", label: "거래대금", def: false },
  { key: "high", label: "고가", def: false }, { key: "low", label: "저가", def: false },
  { key: "market_cap", label: "시가총액", def: false }, { key: "m1", label: "1개월", def: false }, { key: "ytd", label: "올해", def: true },
  { key: "from_high", label: "52주 고점 대비", def: true }, { key: "eps_ttm", label: "4분기 EPS", def: false },
  { key: "per", label: "PER", def: true }, { key: "ev_ebitda", label: "EV/EBITDA", def: false }, { key: "eps_fwd", label: "예상 EPS", def: false },
  { key: "fair", label: "적정주가", def: false }, { key: "upside", label: "상승여력", def: false }, { key: "memo", label: "메모", def: false },
];
const DEFAULT_COLS = COLS.filter((c) => c.def).map((c) => c.key);
const SORTS: [string, string][] = [["mine", "직접 설정한 순"], ["chg_desc", "등락률 높은 순"], ["chg_asc", "등락률 낮은 순"], ["cap", "시가총액 큰 순"],
  ["upside", "상승여력 큰 순"], ["per", "PER 낮은 순"], ["name", "이름 순"]];
const BASIS: [string, string][] = [["+1y", "내년 예상 EPS"], ["0y", "올해 예상 EPS"], ["ttm", "최근 4분기 EPS"]];

const big = (v: number | null | undefined, ccy: string) => (v == null ? "-" : ccy === "KRW" ? wonCompact(v) : usdCompact(v));

export default function Watch() {
  const nav = useNavigate();
  const [group, setGroup] = usePersistentState<string | null>("watch.group", null);
  const [cols, setCols] = usePersistentState<string[]>("watch.cols", DEFAULT_COLS);
  const [sort, setSort] = usePersistentState("watch.sort", "mine");
  const [basis, setBasis] = usePersistentState("watch.basis", "+1y");
  const [board, setBoard] = useState<Board | null>(null);
  const [pending, setPending] = useState<string[]>([]);  // 종목을 아직 안 담은 새 묶음
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const [edit, setEdit] = useState(false);
  const [paste, setPaste] = useState(false);
  const [summary, setSummary] = useState<Page | null>(null);
  const [notes, setNotes] = useState<Page | null>(null);

  const seq = useRef(0);
  const load = (refresh = false, g = group) => {
    const my = ++seq.current;  // 묶음을 빨리 바꿨을 때 늦게 온 응답을 버림
    setLoading(true); setError("");
    const q = new URLSearchParams({ basis, ...(g ? { group: g } : {}), ...(refresh ? { refresh: "true" } : {}) });
    api<Board>(`/watch/board?${q}`)
      .then((b) => { if (my !== seq.current) return; setBoard(b); if (b.group && b.group !== g && !pending.includes(g ?? "")) setGroup(b.group); })
      .catch((e) => { if (my === seq.current) setError(e.message); })
      .finally(() => { if (my === seq.current) setLoading(false); });
  };
  useEffect(() => { load(); }, [group, basis]);  // eslint-disable-line react-hooks/exhaustive-deps

  const groups = useMemo(() => {
    const g = board?.groups ?? [];
    return [...g, ...pending.filter((p) => !g.some((x) => x.name === p)).map((name) => ({ name, count: 0 }))];
  }, [board, pending]);
  const current = group && groups.some((g) => g.name === group) ? group : board?.group ?? null;

  const rows = useMemo(() => {
    const r = [...(board?.group === current ? board?.rows ?? [] : [])];
    const by = (f: (x: Row) => number | null | undefined, dir = -1) => r.sort((a, b) => {
      const x = f(a), y = f(b);
      if (x == null) return 1; if (y == null) return -1;
      return dir * (x - y);
    });
    if (sort === "chg_desc") by((x) => x.change_pct);
    else if (sort === "chg_asc") by((x) => x.change_pct, 1);
    else if (sort === "cap") by((x) => x.market_cap);
    else if (sort === "upside") by((x) => x.upside);
    else if (sort === "per") by((x) => x.per, 1);
    else if (sort === "name") r.sort((a, b) => a.name.localeCompare(b.name, "ko"));
    return r;
  }, [board, sort, current]);

  const act = async (fn: () => Promise<unknown>, reload = true) => {
    try { await fn(); if (reload) load(); } catch (e) { setError(e instanceof Error ? e.message : "실패"); }
  };
  const newGroup = () => {
    const name = window.prompt("새 묶음 이름")?.trim();
    if (!name) return;
    if (groups.some((g) => g.name === name)) { setGroup(name); return; }
    setPending([...pending, name]); setGroup(name);
  };
  const move = (i: number, d: number) => {
    const ids = rows.map((r) => r.id);
    const j = i + d;
    if (j < 0 || j >= ids.length) return;
    [ids[i], ids[j]] = [ids[j], ids[i]];
    act(() => api("/watch/order", { method: "POST", json: { ids } }));
  };
  const show = (k: string) => cols.includes(k);
  const shown = COLS.filter((c) => show(c.key));

  const cell = (r: Row, k: string) => {
    switch (k) {
      case "volume": return <td key={k} className="num">{r.volume == null ? "-" : Math.round(r.volume).toLocaleString("ko-KR")}</td>;
      case "value": return <td key={k} className="num">{big(r.value, r.currency)}</td>;
      case "high": return <td key={k} className="num">{price(r.high, r.currency)}</td>;
      case "low": return <td key={k} className="num">{price(r.low, r.currency)}</td>;
      case "market_cap": return <td key={k} className="num">{big(r.market_cap, r.currency)}</td>;
      case "m1": case "ytd": case "from_high": return <td key={k} className={`num ${tone(r[k])}`}>{sp(r[k])}</td>;
      case "eps_ttm": return <td key={k} className="num">{eps(r.eps_ttm, r.currency)}</td>;
      case "eps_fwd": return <td key={k} className="num">{eps(r.eps_fwd, r.currency)}</td>;
      case "per": return <td key={k} className="num">{r.per != null ? `${r.per.toFixed(1)}배` : r.eps_ttm != null && r.eps_ttm <= 0 ? <span className="muted">적자</span> : "-"}</td>;
      case "ev_ebitda": return <td key={k} className="num">{r.ev_ebitda != null ? `${r.ev_ebitda.toFixed(1)}배` : "-"}</td>;
      case "fair": return <td key={k} className="num">{r.fair != null ? price(r.fair, r.currency) : "-"}{r.calc?.base_is_user && <span className="tag">기준 PER</span>}</td>;
      case "upside": return <td key={k} className={`num ${tone(r.upside)}`}>{sp(r.upside)}</td>;
      case "memo": return <td key={k} className="wrap muted">{r.memo}</td>;
      default: return <td key={k} />;
    }
  };

  return (
    <section className="watch">
      <h2>관심 종목</h2>
      <p className="muted">지켜볼 종목 모음. 이름을 누르면 차트, '적정가' 를 누르면 지금 가격이 평소보다 비싼지 확인</p>

      <ListingAlert onDone={() => load()} />

      <div className="wtabs">
        {groups.map((g) => (
          <button key={g.name} className={g.name === current ? "on" : ""} onClick={() => { setGroup(g.name); setOpen(null); }}>
            {g.name} <b>{g.count}</b>
          </button>
        ))}
        <button className="plus" onClick={newGroup} title="새 묶음">+</button>
        <button className="ghost" onClick={() => setPaste(!paste)}>목록 붙여넣기로 가져오기</button>
        <button className="ghost" onClick={() => notes ? setNotes(null) : api<{ page: Page }>("/watch/notes/onepage").then((x) => setNotes(x.page))}>{notes ? "판단 기록 닫기" : "내 판단 기록 채점"}</button>
      </div>
      {notes && <div className="block"><PgPage page={notes} /></div>}

      {paste && <PasteImport onDone={(g) => { setPaste(false); if (g) setGroup(g); load(false, g ?? group); }} />}

      <div className="toolbar">
        <select value={sort} onChange={(e) => setSort(e.target.value)}>{SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        {current && <AssetSearch clearOnPick width={300} placeholder={`'${current}' 에 종목 추가 (예: 엔비디아)`}
          onPick={(p) => act(() => api("/watch/items", { method: "POST", json: { group: current, provider: p.provider, symbol: p.symbol, name: p.label, asset_class: p.asset_class ?? "equity", currency: p.currency } }).then(() => setPending(pending.filter((x) => x !== current))))} />}
        <button className="ghost" onClick={() => load(true)} disabled={loading} title="EPS, 예상치를 지금 다시 받음 (평소엔 하루 한 번)">새로고침</button>
        <button className={edit ? "" : "ghost"} onClick={() => setEdit(!edit)}>{edit ? "편집 끝" : "편집"}</button>
        {loading && <span className="muted">불러오는 중 (처음엔 종목마다 받느라 느림)</span>}
      </div>

      {rows.length > 0 && <details className="tblset"><summary>표에 보일 항목 고르기</summary>
        <div className="tblset-opts">
          {COLS.map((c) => (
            <label key={c.key} title={help(c.label)}>
              <input type="checkbox" checked={show(c.key)} onChange={() => setCols(show(c.key) ? cols.filter((x) => x !== c.key) : COLS.map((x) => x.key).filter((x) => x === c.key || cols.includes(x)))} />
              {c.label}
            </label>
          ))}
          <label title="적정주가 = 기준 PER x 이 EPS">적정주가 기준
          <select value={basis} onChange={(e) => setBasis(e.target.value)}>{BASIS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        </label>
          <button className="ghost small" onClick={() => setCols(DEFAULT_COLS)}>초기화</button>
        </div>
      </details>}

      {edit && current && (
        <div className="toolbar">
          <button className="ghost" onClick={() => { const n = window.prompt("묶음 이름 바꾸기", current)?.trim(); if (n && n !== current) act(async () => { await api(`/watch/groups/${encodeURIComponent(current)}`, { method: "PATCH", json: { name: n } }); setGroup(n); }, false).then(() => load(false, n)); }}>이름 바꾸기</button>
          <button className="ghost danger" onClick={() => { if (window.confirm(`'${current}' 묶음과 안의 종목 ${rows.length}개를 지울까요`)) act(async () => { await api(`/watch/groups/${encodeURIComponent(current)}`, { method: "DELETE" }); setPending(pending.filter((x) => x !== current)); setGroup(null); }, false).then(() => load(false, null)); }}>묶음 지우기</button>
          {sort !== "mine" && <span className="muted">순서 바꾸기는 '직접 설정한 순' 에서</span>}
        </div>
      )}

      {error && <div className="error">{error}</div>}
      {board && current && rows.length === 0 && !loading && <p className="muted">이 묶음은 비어 있음. 위 검색 칸에서 종목을 담거나 목록을 붙여넣기</p>}
      {board && !groups.length && !loading && <FirstGroups onDone={(g) => { setGroup(g); load(false, g); }} onPaste={() => setPaste(true)} onNew={newGroup} />}

      {rows.length > 0 && (
        <div className="table-wrap">
          <table className="stats wide wtable">
            <thead><tr>
              <th>종목명</th><th className="num">현재가</th><th className="num">전일대비</th>
              {shown.map((c) => <th key={c.key} className={`${c.key === "memo" ? "" : "num"} ${help(c.label) ? "has-help" : ""}`} title={help(c.label)}>{c.label}</th>)}
              <th></th>
            </tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <Fragment key={r.id}>
                  <tr className={open === r.id ? "opened" : ""}>
                    <td>
                      <button className="wname" onClick={() => { if (r.provider === "manual") return; localStorage.setItem("lt:market.asset", JSON.stringify({ provider: r.provider, symbol: r.symbol, label: r.name, group: "관심 종목" })); nav("/market"); }}>
                        <Mono name={r.name} /><span><span>{r.name}</span><small>{r.provider === "manual" ? "비상장" : r.symbol}</small></span>
                      </button>
                    </td>
                    <td className="num strong">{r.price != null ? price(r.price, r.currency) : <span className="muted">{r.note || "-"}</span>}</td>
                    <td className={`num ${tone(r.change)}`}>
                      {r.change == null ? "-" : r.change === 0 ? "0 (0.00%)" : <>{r.change > 0 ? "▲" : "▼"} {price(Math.abs(r.change), r.currency)} ({sp(r.change_pct)})</>}
                    </td>
                    {shown.map((c) => cell(r, c.key))}
                    <td className="nowrap">
                      {edit ? (
                        <>
                          {sort === "mine" && <><button className="link" onClick={() => move(i, -1)} disabled={i === 0}>위</button> <button className="link" onClick={() => move(i, 1)} disabled={i === rows.length - 1}>아래</button> </>}
                          <button className="link danger" onClick={() => act(() => api(`/watch/items/${r.id}`, { method: "DELETE" }))}>빼기</button>
                        </>
                      ) : r.provider !== "manual" ? (
                        <button className="link calc" onClick={() => setOpen(open === r.id ? null : r.id)}>{open === r.id ? "닫기" : "적정가"}</button>
                      ) : r.memo ? <span className="muted" title={r.memo}>메모</span> : null}
                    </td>
                  </tr>
                  {open === r.id && (
                    <tr className="calc-row"><td colSpan={4 + shown.length}><EasyValue provider={r.provider} symbol={r.symbol} name={r.name} /><Deep><Analysis itemId={r.id} basis={basis} onSaved={() => load()} /></Deep></td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {rows.length > 0 && (
        <div className="toolbar">
          <button className="ghost" onClick={() => summary ? setSummary(null) : api<{ page: Page }>("/watchlist/onepage").then((x) => setSummary(x.page))}>{summary ? "한 장 요약 닫기" : "전체 관심 종목 한 장 요약"}</button>
        </div>
      )}
      {summary && <PgPage page={summary} />}
    </section>
  );
}

/** 자세한 계산은 눌렀을 때만 (처음 쓰는 사람에게는 어려움) */
function Deep({ children }: { children: ReactNode }) {
  const [on, setOn] = useState(false);
  return on ? <>{children}</> : <button className="link ink" onClick={() => setOn(true)}>자세한 계산과 내 판단 기록</button>;
}

type Pack = { id: string; name: string; items: string[] };

/** 관심 종목이 하나도 없을 때: 추천 묶음으로 바로 시작 */
function FirstGroups({ onDone, onPaste, onNew }: { onDone: (group: string) => void; onPaste: () => void; onNew: () => void }) {
  const [packs, setPacks] = useState<Pack[]>([]);
  const [busy, setBusy] = useState("");
  useEffect(() => { api<Pack[]>("/watchlist/groups").then(setPacks); }, []);
  const add = async (p: Pack) => {
    setBusy(p.id);
    try { await api(`/watchlist/groups/${p.id}`, { method: "POST" }); onDone(p.name); } finally { setBusy(""); }
  };
  return (
    <div className="start">
      <h3>관심 종목 담기</h3>
      <p className="muted">아래 묶음으로 바로 시작하거나 <button className="link ink" onClick={onNew}>빈 묶음 만들기</button>, <button className="link ink" onClick={onPaste}>메모장 목록 붙여넣기</button></p>
      <div className="table-wrap"><table className="stats wide"><tbody>{packs.map((p) => (
        <tr key={p.id}><th>{p.name}</th><td className="wrap">{p.items.join(", ")}</td>
          <td><button className="small" disabled={!!busy} onClick={() => add(p)}>{busy === p.id ? "담는 중" : "담기"}</button></td></tr>
      ))}</tbody></table></div>
    </div>
  );
}

type Cand = { symbol: string; name: string; asset_class: string; currency: string; provider: string };
type PRow = { group: string; line: string; candidates: Cand[]; pick: number };  // pick -1 = 비상장으로 이름만

/** 메모장에 적어 둔 목록을 그대로: 빈 줄 다음 첫 줄이 묶음 이름, 나머지는 종목 (한글, 영문, 티커 다 됨) */
function PasteImport({ onDone }: { onDone: (group: string | null) => void }) {
  const [text, setText] = useState("");
  const [rows, setRows] = useState<PRow[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");  // 실패 안내
  const preview = async () => {
    setBusy(true); setMsg("");
    try {
      const r = await api<{ rows: Omit<PRow, "pick">[] }>("/watch/import/preview", { method: "POST", json: { text } });
      setRows(r.rows.map((x) => ({ ...x, pick: x.candidates.length ? 0 : -1 })));
    } catch (e) { setMsg(e instanceof Error ? e.message : "실패"); } finally { setBusy(false); }
  };
  const commit = async () => {
    if (!rows) return;
    setBusy(true);
    try {
      const items = rows.filter((r) => r.pick !== -2).map((r) => {
        const c = r.pick >= 0 ? r.candidates[r.pick] : null;
        return { group: r.group, line: r.line, ...(c ? { provider: c.provider, symbol: c.symbol, name: c.name, asset_class: c.asset_class, currency: c.currency } : {}) };
      });
      await api("/watch/import", { method: "POST", json: { items } });
      onDone(rows[0]?.group ?? null);
    } catch (e) { setMsg(e instanceof Error ? e.message : "실패"); } finally { setBusy(false); }
  };
  return (
    <div className="block paste">
      {!rows ? (
        <>
          <p className="muted">메모장 목록을 그대로 붙여넣기. 빈 줄 다음 첫 줄 = 묶음 이름 (예: M7, 관심, 국내 주식), 나머지 줄 = 종목</p>
          <textarea rows={10} value={text} onChange={(e) => setText(e.target.value)} placeholder={"M7\n테슬라\n애플\n\n국내 주식\n삼성전자\nSK 하이닉스"} />
          <div className="toolbar"><button onClick={preview} disabled={busy || !text.trim()}>{busy ? "종목 찾는 중" : "종목 찾기"}</button></div>
        </>
      ) : (
        <>
          <p className="muted">찾은 종목 확인. 틀리면 다른 후보를 고르거나 '비상장 (이름만)', '빼기'</p>
          <div className="table-wrap"><table className="stats wide">
            <thead><tr><th>묶음</th><th>적은 이름</th><th>찾은 종목</th></tr></thead>
            <tbody>{rows.map((r, i) => (
              <tr key={i} className={r.pick < 0 ? "dim" : ""}>
                <td>{r.group}</td><td>{r.line}</td>
                <td><select value={r.pick} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, pick: Number(e.target.value) } : x)))}>
                  {r.candidates.map((c, k) => <option key={k} value={k}>{c.name} ({c.symbol})</option>)}
                  <option value={-1}>비상장 (이름만, 시세 없음)</option>
                  <option value={-2}>빼기</option>
                </select></td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="toolbar">
            <button onClick={commit} disabled={busy}>{busy ? "담는 중" : `${rows.filter((r) => r.pick !== -2).length}개 담기`}</button>
            <button className="ghost" onClick={() => setRows(null)}>다시 붙여넣기</button>
          </div>
        </>
      )}
      {msg && <div className="error">{msg}</div>}
    </div>
  );
}

type Listing = { asset_id: number; name: string; groups: string[]; candidate: { provider: string; symbol: string; name: string; currency: string; listed_name: string } };

/** 비상장으로 담아 둔 종목이 상장했으면 알림 (이름으로 찾음 → 바꾸기는 직접 확인 후) */
function ListingAlert({ onDone }: { onDone: () => void }) {
  const [items, setItems] = useState<Listing[]>([]);
  const [hidden, setHidden] = usePersistentState<number[]>("watch.listing.hidden", []);
  const [msg, setMsg] = useState("");
  useEffect(() => { api<Listing[]>("/watch/listing-check").then(setItems).catch(() => setItems([])); }, []);
  const show = items.filter((x) => !hidden.includes(x.asset_id));
  if (!show.length && !msg) return null;
  const convert = async (x: Listing) => {
    const c = x.candidate;
    await api("/watch/convert", { method: "POST", json: { asset_id: x.asset_id, provider: c.provider, symbol: c.symbol, name: c.name, currency: c.currency } });
    setItems(items.filter((y) => y.asset_id !== x.asset_id));
    setMsg(`${x.name} → ${c.symbol} 로 바꿈 (묶음, 메모 그대로)`);
    onDone();
  };
  return (
    <div className="listing-alert">
      <b>비상장으로 담아 둔 종목이 상장된 것 같음</b>
      {show.map((x) => (
        <div key={x.asset_id} className="la-row">
          <span>{x.name} <span className="muted">({x.groups.join(", ")})</span> → <b>{x.candidate.symbol}</b> <span className="muted">{x.candidate.listed_name}</span></span>
          <button className="small" onClick={() => convert(x)}>티커로 바꾸기</button>
          <button className="link" onClick={() => setHidden([...hidden, x.asset_id])}>아님</button>
        </div>
      ))}
      {msg && <span className="ok">{msg}</span>}
    </div>
  );
}
