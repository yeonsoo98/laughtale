import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";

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
