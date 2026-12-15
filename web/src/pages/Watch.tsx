import { Fragment, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { usePersistentState } from "../lib/persist";
import { AssetSearch } from "../components/AssetSearch";
import { wonCompact, usdCompact } from "../poneglyph/format";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";
import { help } from "../lib/glossary";

type Quarter = { quarter: string; actual: number; estimate: number | null; surprise: number | null; method: string };
type Calc = { quarters: Quarter[]; method: string[]; eps_fwd_label: string; analysts: number | null; yahoo: string | null; at: string | null; issue: string; base_is_user?: boolean };
type Row = {
  id: number; key: string; provider: string; symbol: string; name: string; currency: string; memo: string; target_per: number | null; note?: string;
  price?: number; change?: number; change_pct?: number; open?: number; high?: number; low?: number; volume?: number; value?: number;
  m1?: number | null; ytd?: number | null; from_high?: number | null; market_cap?: number | null;
  eps_ttm?: number | null; per?: number | null; eps_fwd?: number | null; base_per?: number | null; fair?: number | null; upside?: number | null; calc?: Calc | null;
};
type Board = { groups: { name: string; count: number }[]; group: string | null; rows: Row[] };

const COLS: { key: string; label: string; def: boolean }[] = [
  { key: "volume", label: "거래량", def: true }, { key: "value", label: "거래대금", def: false },
  { key: "high", label: "고가", def: false }, { key: "low", label: "저가", def: false },
  { key: "market_cap", label: "시가총액", def: true }, { key: "m1", label: "1개월", def: false }, { key: "ytd", label: "올해", def: true },
  { key: "from_high", label: "52주 고점 대비", def: false }, { key: "eps_ttm", label: "4분기 EPS", def: false },
  { key: "per", label: "PER", def: true }, { key: "eps_fwd", label: "예상 EPS", def: false },
  { key: "fair", label: "적정주가", def: true }, { key: "upside", label: "상승여력", def: true }, { key: "memo", label: "메모", def: false },
];
const DEFAULT_COLS = COLS.filter((c) => c.def).map((c) => c.key);
const SORTS: [string, string][] = [["mine", "직접 설정한 순"], ["chg_desc", "등락률 높은 순"], ["chg_asc", "등락률 낮은 순"], ["cap", "시가총액 큰 순"],
  ["upside", "상승여력 큰 순"], ["per", "PER 낮은 순"], ["name", "이름 순"]];
const BASIS: [string, string][] = [["+1y", "내년 예상 EPS"], ["0y", "올해 예상 EPS"], ["ttm", "최근 4분기 EPS"]];

const price = (v: number | null | undefined, ccy: string) =>
  v == null ? "-" : ccy === "KRW" ? Math.round(v).toLocaleString("ko-KR") : v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const big = (v: number | null | undefined, ccy: string) => (v == null ? "-" : ccy === "KRW" ? wonCompact(v) : usdCompact(v));
const eps = (v: number | null | undefined, ccy: string) => (v == null ? "-" : ccy === "KRW" ? Math.round(v).toLocaleString("ko-KR") : v.toFixed(2));
const sp = (v: number | null | undefined) => (v == null ? "-" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? "up" : "down");
const qLabel = (d: string) => `${d.slice(2, 4)}.${d.slice(5, 7)}`;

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

  const load = (refresh = false, g = group) => {
    setLoading(true); setError("");
    const q = new URLSearchParams({ basis, ...(g ? { group: g } : {}), ...(refresh ? { refresh: "true" } : {}) });
    api<Board>(`/watch/board?${q}`)
      .then((b) => { setBoard(b); if (b.group && b.group !== g && !pending.includes(g ?? "")) setGroup(b.group); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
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
      case "fair": return <td key={k} className="num">{r.fair != null ? price(r.fair, r.currency) : "-"}{r.calc?.base_is_user && <span className="tag">기준 PER</span>}</td>;
      case "upside": return <td key={k} className={`num ${tone(r.upside)}`}>{sp(r.upside)}</td>;
      case "memo": return <td key={k} className="wrap muted">{r.memo}</td>;
      default: return <td key={k} />;
    }
  };

  return (
    <section className="watch">
      <h2>관심 종목</h2>
      <p className="muted">묶음별로 한눈에. 종목 이름을 누르면 차트, '계산' 을 누르면 PER 와 적정주가를 어떻게 구했는지</p>

      <div className="wtabs">
        {groups.map((g) => (
          <button key={g.name} className={g.name === current ? "on" : ""} onClick={() => { setGroup(g.name); setOpen(null); }}>
            {g.name} <b>{g.count}</b>
          </button>
        ))}
        <button className="plus" onClick={newGroup} title="새 묶음">+</button>
        <button className="ghost" onClick={() => setPaste(!paste)}>목록 붙여넣기로 가져오기</button>
      </div>

      {paste && <PasteImport onDone={(g) => { setPaste(false); if (g) setGroup(g); load(false, g ?? group); }} />}

      <div className="toolbar">
        <select value={sort} onChange={(e) => setSort(e.target.value)}>{SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        <label title="적정주가 = 기준 PER x 이 EPS">적정주가 기준
          <select value={basis} onChange={(e) => setBasis(e.target.value)}>{BASIS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        </label>
        {current && <AssetSearch clearOnPick width={300} placeholder={`'${current}' 에 종목 추가 (예: 엔비디아)`}
          onPick={(p) => act(() => api("/watch/items", { method: "POST", json: { group: current, provider: p.provider, symbol: p.symbol, name: p.label, asset_class: p.asset_class ?? "equity", currency: p.currency } }).then(() => setPending(pending.filter((x) => x !== current))))} />}
        <button className="ghost" onClick={() => load(true)} disabled={loading} title="EPS, 예상치를 지금 다시 받음 (평소엔 하루 한 번)">새로고침</button>
        <button className={edit ? "" : "ghost"} onClick={() => setEdit(!edit)}>{edit ? "편집 끝" : "편집"}</button>
        {loading && <span className="muted">불러오는 중 (처음엔 종목마다 받느라 느림)</span>}
      </div>

      <div className="tblset">
        <div className="tblset-head"><b>표 설정</b><button className="ghost small" onClick={() => setCols(DEFAULT_COLS)}>초기화</button></div>
        <div className="tblset-opts">
          {COLS.map((c) => (
            <label key={c.key} title={help(c.label)}>
              <input type="checkbox" checked={show(c.key)} onChange={() => setCols(show(c.key) ? cols.filter((x) => x !== c.key) : COLS.map((x) => x.key).filter((x) => x === c.key || cols.includes(x)))} />
              {c.label}
            </label>
          ))}
        </div>
      </div>

      {edit && current && (
        <div className="toolbar">
          <button className="ghost" onClick={() => { const n = window.prompt("묶음 이름 바꾸기", current)?.trim(); if (n && n !== current) act(async () => { await api(`/watch/groups/${encodeURIComponent(current)}`, { method: "PATCH", json: { name: n } }); setGroup(n); }, false).then(() => load(false, n)); }}>이름 바꾸기</button>
          <button className="ghost danger" onClick={() => { if (window.confirm(`'${current}' 묶음과 안의 종목 ${rows.length}개를 지울까요`)) act(async () => { await api(`/watch/groups/${encodeURIComponent(current)}`, { method: "DELETE" }); setPending(pending.filter((x) => x !== current)); setGroup(null); }, false).then(() => load(false, null)); }}>묶음 지우기</button>
          {sort !== "mine" && <span className="muted">순서 바꾸기는 '직접 설정한 순' 에서</span>}
        </div>
      )}

      {error && <div className="error">{error}</div>}
      {board && current && rows.length === 0 && !loading && <p className="muted">이 묶음은 비어 있음. 위 검색 칸에서 종목을 담거나 목록을 붙여넣기</p>}
      {!groups.length && !loading && <p className="muted">관심 종목이 없음. '+' 로 묶음을 만들거나 '목록 붙여넣기로 가져오기'</p>}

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
                        <span>{r.name}</span><small>{r.provider === "manual" ? "비상장" : r.symbol}</small>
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
                        <button className="link calc" onClick={() => setOpen(open === r.id ? null : r.id)}>{open === r.id ? "닫기" : "계산"}</button>
                      ) : r.memo ? <span className="muted" title={r.memo}>메모</span> : null}
                    </td>
                  </tr>
                  {open === r.id && (
                    <tr className="calc-row"><td colSpan={4 + shown.length}><CalcCard r={r} onSaved={() => load()} /></td></tr>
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

/** '계산' 을 누르면 펼쳐지는 비고: 4분기 EPS, PER, 기준 PER, 예상 EPS, 적정주가 순서 */
function CalcCard({ r, onSaved }: { r: Row; onSaved: () => void }) {
  const c = r.calc;
  const [per, setPer] = useState(r.target_per ? String(r.target_per) : "");
  const [memo, setMemo] = useState(r.memo);
  const [msg, setMsg] = useState("");
  const save = async (body: object) => {
    await api(`/watch/items/${r.id}`, { method: "PATCH", json: body });
    setMsg("저장"); onSaved();
  };
  if (!c) return <div className="calc-card"><p className="muted">EPS 자료 없음</p></div>;
  const qs = c.quarters;
  const method = c.method.map((m) => (m === "gaap" ? "GAAP (회계 기준 그대로)" : m === "normalized" ? "조정 EPS (non-GAAP)" : m)).join(", ");
  return (
    <div className="calc-card">
      {qs.length > 0 && (
        <div className="quarters">
          {qs.map((q) => (
            <div key={q.quarter} className="q">
              <small>{qLabel(q.quarter)} 분기</small>
              <b>{eps(q.actual, r.currency)}</b>
              {q.surprise != null && <small className={tone(q.surprise)}>예상 대비 {sp(q.surprise * 100)}</small>}
            </div>
          ))}
        </div>
      )}
      <ol className="steps">
        {r.eps_ttm != null && <li><span>최근 4분기 EPS 합</span><span>{qs.map((q) => eps(q.actual, r.currency)).join(" + ")} = <b>{eps(r.eps_ttm, r.currency)}</b></span></li>}
        {r.per != null && <li><span>non-GAAP PER</span><span>현재가 {price(r.price, r.currency)} ÷ {eps(r.eps_ttm, r.currency)} = <b>{r.per.toFixed(1)}배</b></span></li>}
        {r.base_per != null && <li><span>기준 PER</span><span><b>{r.base_per.toFixed(1)}배</b> {c.base_is_user ? "(직접 정한 값)" : "(지금 PER 이 유지된다고 가정)"}</span></li>}
        {r.eps_fwd != null && r.per != null && <li><span>{c.eps_fwd_label} EPS</span><span><b>{eps(r.eps_fwd, r.currency)}</b>{c.analysts ? ` (애널리스트 ${c.analysts}명 평균)` : ""}</span></li>}
        {r.fair != null && <li><span>적정주가</span><span>{r.base_per!.toFixed(1)} x {eps(r.eps_fwd, r.currency)} = <b>{price(r.fair, r.currency)}</b> <span className={tone(r.upside)}>(현재가 대비 {sp(r.upside)})</span></span></li>}
      </ol>
      {c.issue && <p className="calc-issue">{c.issue}</p>}
      <div className="calc-edit">
        <label>기준 PER 직접 정하기 <input type="number" step="0.5" min={0} value={per} placeholder={r.per ? r.per.toFixed(1) : "예: 25"} onChange={(e) => setPer(e.target.value)} style={{ width: 90 }} /></label>
        <button className="ghost small" onClick={() => save(per ? { target_per: Number(per) } : { clear_target: true })}>적용</button>
        {r.target_per != null && <button className="link" onClick={() => { setPer(""); save({ clear_target: true }); }}>지금 PER 로 되돌리기</button>}
        <label>메모 <input value={memo} onChange={(e) => setMemo(e.target.value)} style={{ width: 260 }} /></label>
        <button className="ghost small" onClick={() => save({ memo })}>저장</button>
        {msg && <span className="ok">{msg}</span>}
      </div>
      <p className="muted small-note">
        출처 Yahoo Finance Analysis ({c.yahoo}){method ? `, EPS 방식 ${method}` : ""}{c.at ? `, ${c.at.slice(0, 10)} 받음` : ""}.
        대략값: 배수가 유지되고 예상치가 맞는다는 가정, 업종 평균과 금리, 성장 둔화는 반영 안 함
      </p>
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
  const [msg, setMsg] = useState("");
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
      const res = await api<{ added: number; skipped: number }>("/watch/import", { method: "POST", json: { items } });
      setMsg(`${res.added}개 추가, ${res.skipped}개는 이미 있음`);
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
      {msg && <p className="ok">{msg}</p>}
    </div>
  );
}
