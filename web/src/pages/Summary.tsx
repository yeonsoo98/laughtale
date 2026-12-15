import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";
import { usePersistentState } from "../lib/persist";

/** 처음 쓰는 사람을 위한 순서. 다 하면 사라지고, 닫을 수도 있음 */
function StartGuide() {
  const [hidden, setHidden] = usePersistentState("start.hidden", false);
  const [state, setState] = useState<{ accounts: number; txs: number; watch: number } | null>(null);
  useEffect(() => {
    Promise.all([api<unknown[]>("/accounts"), api<unknown[]>("/transactions"), api<unknown[]>("/watchlist")])
      .then(([a, t, w]) => setState({ accounts: a.length, txs: t.length, watch: w.length }))
      .catch(() => setState(null));
  }, []);
  if (hidden || !state) return null;
  const steps = [
    { done: state.watch > 0, text: <>관심 종목 담기: <Link to="/watch">관심 종목</Link> 에서 검색해 담거나 메모장 목록을 붙여넣기</> },
    { done: state.accounts > 0, text: <>계좌 만들기: <Link to="/portfolio">계좌, 거래</Link> 에서 증권사와 계좌 종류 (일반, ISA, 연금)</> },
    { done: state.txs > 0, text: <>거래 넣기: 한 건씩 입력하거나 CSV 로 한 번에. 그러면 이 화면에 내 자산 한 장이 생김</> },
    { done: false, text: <>실험해 보기: <Link to="/backtest">백테스트</Link> 에서 프리셋을 고르고 실행, "그때 샀다면" 으로 과거 매수 결과 확인</> },
  ];
  if (steps.slice(0, 3).every((x) => x.done)) return null;
  return (
    <div className="start">
      <div className="row-between"><h3>시작하기</h3><button className="link" onClick={() => setHidden(true)}>닫기</button></div>
      <ol>{steps.map((x, i) => <li key={i} className={x.done ? "done" : ""}>{x.text}</li>)}</ol>
    </div>
  );
}

export default function Summary() {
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
  if (!page) return <p className="muted">시세와 환율을 반영해 계산 중</p>;
  const empty = !!page.empty;
  return (
    <>
      <StartGuide />
      <PgPage
        page={page}
        actions={empty ? <Link className="btn" to="/portfolio">계좌, 거래 입력하기</Link> : (
          <>
            <button className="ghost" onClick={load}>새로 계산</button>
            <button onClick={save}>오늘 요약 기록</button>
          </>
        )}
      />
      {saved && <p className="ok">{saved}</p>}
    </>
  );
}
