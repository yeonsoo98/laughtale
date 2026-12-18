import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { CONCEPTS } from "../lib/concepts";

type Ind = { key: string; name: string; unit: string; value: number; change: number; change_kind: string; big: boolean; date: string; concept: string | null; source: string };
type Card = {
  day: string; indicators: Ind[]; lines: string[]; big: string[]; concepts: string[]; made_at: string | null;
  schedule: { date: string | null; name: string; source: { name: string; url: string } | null; verified: boolean }[];
  headlines: { title: string; link: string; source: string }[]; comment: string | null; comment_model: string | null;
};

const val = (i: Ind) => (["원", "달러", "pt"].includes(i.unit) ? `${Math.round(i.value).toLocaleString()}${i.unit === "pt" ? "" : i.unit}` : `${i.value.toFixed(2)}${i.unit}`);
const move = (i: Ind) => {
  const s = i.change > 0 ? "+" : i.change < 0 ? "-" : "";
  return i.change_kind === "pct" ? `${s}${Math.abs(i.change * 100).toFixed(1)}%` : `${s}${Math.abs(i.change).toFixed(2)}%p`;
};
const title = (id: string) => CONCEPTS.find((c) => c.id === id)?.title ?? id;

/** 오늘의 거시경제: 숫자로 만든 한 줄, 지표 표, 다가오는 일정, 헤드라인(제목과 링크만). 매수, 매도 권유 없음 */
export function MacroToday() {
  const [c, setC] = useState<Card | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Card>("/public/macro/today").then(setC, (e) => setError(e.message)); }, []);
  if (error) return <div className="error">{error}</div>;
  if (!c) return <div className="skel" style={{ height: 320 }} />;
  const made = c.made_at ? new Date(c.made_at).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" }) : c.day;
  return (
    <div className="card macro">
      <ul className="macro-lines">{c.lines.map((l) => <li key={l}>{l}</li>)}</ul>
      {c.comment && <p className="macro-ai"><span className="macro-ai-tag">AI 가 숫자만 보고 쓴 문장</span>{c.comment}</p>}
      <div className="macro-wrap">
        <table className="lp-table macro-table">
          <thead><tr><th>지표</th><th>값</th><th>전 거래일 대비</th><th>기준일</th></tr></thead>
          <tbody>{c.indicators.map((i) => (
            <tr key={i.key} className={i.big ? "on" : ""}>
              <td>{i.concept ? <Link to={`/learn/${i.concept}`}>{i.name}</Link> : i.name}</td>
              <td>{val(i)}</td>
              <td className={i.change > 0 ? "up" : i.change < 0 ? "down" : ""}>{move(i)}</td>
              <td>{i.date.slice(5).replace("-", "/")}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      {c.concepts.length > 0 && <p className="macro-concepts">오늘 함께 읽기: {c.concepts.map((id) => <Link key={id} to={`/learn/${id}`}>{title(id)}</Link>)}</p>}
      <div className="lp-row2 macro-sub">
        <div>
          <h4>다가오는 일정</h4>
          <ul>{c.schedule.map((s) => (
            <li key={s.name + s.date}>{s.date ? `${s.date.slice(5).replace("-", "/")} ${s.name}` : s.name}
              {s.source ? <> (<a href={s.source.url} target="_blank" rel="noreferrer">{s.source.name}</a>)</> : <em className="rb-pending">확인 중</em>}</li>
          ))}</ul>
        </div>
        {c.headlines.length > 0 && <div className="macro-news">
          <h4>공식 발표 제목</h4>
          <ul>{c.headlines.map((h) => <li key={h.link}><a href={h.link} target="_blank" rel="noreferrer">{h.title}</a> <small>{h.source}</small></li>)}</ul>
        </div>}
      </div>
      <p className="hint">{made} 기준. 출처: {[...new Set(c.indicators.map((i) => i.source))].join(", ")}. 개인 확인용 표시는 서비스 공개 전 다른 출처로 바꿈. 정보 제공용이며 특정 상품 추천이 아님</p>
    </div>
  );
}
