import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { LineChart } from "../components/PriceChart";
import { Mono } from "../components/Icon";
import { MonthCard, type PlanState } from "../components/MonthCard";
import { SERIES, lineSeries } from "../poneglyph/PgPage";
import { fmt, toneOf, wonCompact } from "../poneglyph/format";
import type { Page } from "../poneglyph/types";
import { usePersistentState } from "../lib/persist";

/** 처음 쓰는 사람을 위한 순서. 다 하면 사라지고, 닫을 수도 있음 */
function StartGuide() {
  const [hidden, setHidden] = usePersistentState("start.hidden", false);
  const [state, setState] = useState<{ accounts: number; txs: number; plan: unknown } | null>(null);
  useEffect(() => {
    Promise.all([api<unknown[]>("/accounts"), api<unknown[]>("/transactions"), api<{ plan: unknown }>("/plan")])
      .then(([a, t, w]) => setState({ accounts: a.length, txs: t.length, plan: w.plan }))
      .catch(() => setState(null));
  }, []);
  if (hidden || !state) return null;
  const steps = [
    { done: !!state.plan, text: <span><Link to="/plan">적립 계획</Link>에서 매달 얼마씩 어디에 넣을지 정하기</span> },
    { done: state.accounts > 0, text: <span><Link to="/portfolio">계좌, 거래</Link>에서 가진 계좌 만들기 (연금저축, ISA, 일반)</span> },
    { done: state.txs > 0, text: <span>이번 달에 산 것을 입력. 그러면 여기에 내 자산과 이번 달 적립이 표시됨</span> },
  ];
  if (steps.every((x) => x.done)) return null;
  return (
    <div className="start">
      <div className="row-between"><h3>시작하기</h3><button className="link" onClick={() => setHidden(true)}>닫기</button></div>
      <ol>{steps.map((x, i) => <li key={i} className={x.done ? "done" : ""}>{x.text}</li>)}</ol>
    </div>
  );
}

type Hold = { name: string; account: string; class: string; value: number; weight: number; ret: number; pnl: number; fx?: number };

function Share({ title, data }: { title: string; data: Record<string, any>[] }) {
  return (
    <section className="card" style={{ marginTop: 18 }}>
      <h3>{title}</h3>
      <div className="stack" aria-hidden="true">{data.map((d, i) => <i key={d.label} style={{ flex: d.value, background: SERIES[i % SERIES.length] }} />)}</div>
      <ul className="stack-key">{data.map((d, i) => <li key={d.label}><i style={{ background: SERIES[i % SERIES.length] }} />{d.label}<b>{d.value.toFixed(1)}%</b></li>)}</ul>
    </section>
  );
}

/** 자산이 있을 때의 홈. 같은 한 장 명세를 큰 숫자, 추이, 보유, 비중 순서로 배치 */
function Dashboard({ page, month, actions }: { page: Page; month: ReactNode; actions: ReactNode }) {
  const fig = (k: string) => page.figures.find((f) => f.key === k);
  const total = Number(fig("total")?.value ?? 0), ret = Number(fig("ret")?.value ?? 0), pnl = Number(fig("pnl")?.value ?? 0);
  const periods = page.figures.filter((f) => f.key.startsWith("period_"));
  const line = page.charts.find((c) => c.kind === "line");
  const lines = useMemo(() => (line ? lineSeries(line) : []), [line]);
  const holds = (page.table?.rows ?? []) as unknown as Hold[];
  return (
    <div className="pg home">
      <header className="pg-head"><div><h2>내 자산</h2><p className="muted">{page.asof} 기준, {page.subtitle}</p></div><div className="pg-actions">{actions}</div></header>
      <section className="card home-hero">
        <p className="muted" style={{ margin: 0 }}>총 평가액</p>
        <p className="home-total">{Math.round(total).toLocaleString("ko-KR")}<small>원</small></p>
        <p className={`home-delta ${toneOf(pnl)}`}>{pnl > 0 ? "+" : ""}{wonCompact(pnl)} ({fmt(ret, "signed_pct")})<span>원금 대비</span></p>
        {periods.length > 0 && <dl className="periods">{periods.map((p) => <div key={p.key}><dt>{p.label}</dt><dd className={toneOf(p.value)}>{fmt(p.value, "signed_pct")}</dd></div>)}</dl>}
        {line && <><p className="pg-legend" title={line.note}>{lines.map((l) => <span key={l.name}><i style={{ background: l.color }} />{l.name}</span>)}</p><LineChart height={270} series={lines} area /></>}
      </section>
      {month}
      <div className="home-grid">
        <section className="card" style={{ marginTop: 18 }}>
          <div className="row-between"><h3>보유 종목</h3><Link to="/portfolio" className="muted">거래 입력</Link></div>
          <ul className="hold">{holds.map((h, i) => (
            <li key={i}><Mono name={h.name} /><span><b>{h.name}</b><small>{h.account}, {h.class}, 비중 {h.weight}%</small></span>
              <span className="r"><b>{fmt(h.value, "won")}</b><small className={toneOf(h.pnl)}>{h.pnl > 0 ? "+" : ""}{fmt(h.pnl, "won")} ({fmt(h.ret, "signed_pct")})</small>
                {h.fx ? <Link to="/learn/fx-effect" className="hold-fx">그중 환율 {h.fx > 0 ? "+" : ""}{wonCompact(h.fx)}</Link> : null}</span></li>
          ))}</ul>
        </section>
        <div>{page.charts.filter((c) => c.kind === "hbar").map((c) => <Share key={c.title} title={c.title} data={c.data} />)}
          <section className="card" style={{ marginTop: 18 }}><h3>확인할 점</h3><ul className="pg-insights" style={{ border: "none", margin: 0, padding: "6px 0 0" }}>{page.insights.filter((s) => !s.startsWith("기간 수익률")).map((s) => <li key={s}>{s}</li>)}</ul></section>
        </div>
      </div>
      <footer className="pg-sources">수익률은 환율 변화를 포함한 원화 기준. 기간 수익률은 입출금 효과 제외. 출처: {page.sources.map((x) => `${x.name} (${x.method})`).join(" / ")}</footer>
    </div>
  );
}

export default function Summary() {
  const [plan, setPlan] = useState<PlanState | null>(null);
  useEffect(() => { api<PlanState>("/plan").then(setPlan).catch(() => {}); }, []);
  const [page, setPage] = useState<Page | null>(null);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");

  const load = () => api<Page>("/portfolio/onepage").then(setPage).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  const save = async () => {
    setSaved("");
    try {
      const r = await api<{ asof: string }>("/portfolio/onepage/save", { method: "POST" });
      setSaved(`${r.asof} 요약을 기록에 저장`);
    } catch (e) { setError(e instanceof Error ? e.message : "저장 실패"); }
  };

  if (error) return <div className="error">{error}</div>;
  if (!page) return <div className="skel-page" role="status" aria-label="시세와 환율을 반영해 계산 중"><div className="skel" style={{ height: 34, width: 160 }} /><div className="skel" style={{ height: 460 }} /><div className="skel" style={{ height: 300 }} /></div>;
  const note = saved && <p className="ok">{saved}</p>;
  return (
    <>
      <StartGuide />
      {page.empty ? plan?.plan ? <MonthCard s={plan} onChange={setPlan} /> : <section className="card"><h3>아직 입력한 거래가 없음</h3><p className="muted">계좌와 거래를 넣으면 총 평가액, 수익률, 비중이 여기에 표시됨</p><Link className="btn ghost" to="/portfolio">계좌, 거래 입력하기</Link></section>
        : <>{note}<Dashboard page={page} month={plan && <MonthCard s={plan} onChange={setPlan} />} actions={<><button className="ghost" onClick={load}>새로 계산</button><button onClick={save}>오늘 요약 기록</button></>} /></>}
    </>
  );
}
