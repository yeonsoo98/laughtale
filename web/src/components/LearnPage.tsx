import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { CONCEPTS, type ConceptId } from "../lib/concepts";

export type Source = { name: string; url?: string };

/** 배우기 개념 한 쪽: 정의, 그림, 내 돈과의 관계, 숫자 예시, 조심할 점, 출처. 모든 개념이 같은 틀 */
export function LearnPage({ id, one, figure, mine, example, traps, sources, asof, pending }: {
  id: ConceptId; one: ReactNode; figure: ReactNode; mine: ReactNode; example: ReactNode; traps: ReactNode[];
  sources: Source[]; asof: string; pending?: string[];
}) {
  const c = CONCEPTS.find((x) => x.id === id)!;
  const group = CONCEPTS.filter((x) => x.group === c.group);
  const at = group.findIndex((x) => x.id === id), next = group[at + 1];
  return (
    <article className="lp">
      <p className="lp-crumb"><Link to="/learn">배우기</Link> / {c.group}</p>
      <h2>{c.title}</h2>
      <p className="lp-one">{one}</p>
      <section className="lp-sec"><h3>그림으로 보기</h3>{figure}</section>
      <section className="lp-sec lp-mine"><h3>내 돈과는</h3>{mine}</section>
      <section className="lp-sec"><h3>숫자로 보기</h3>{example}</section>
      <section className="lp-sec"><h3>조심할 점</h3><ul className="lp-traps">{traps.map((t, i) => <li key={i}>{t}</li>)}</ul></section>
      <footer className="lp-src">
        {pending && pending.length > 0 && <p className="lp-pending">확인 중: {pending.join(", ")}. 공식 원문을 확인하면 바뀔 수 있음</p>}
        <p>{asof} 기준. 출처: {sources.map((s, i) => <span key={s.name}>{i > 0 && ", "}{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a> : s.name}</span>)}. 정보 제공용이며 특정 상품을 권하지 않음</p>
      </footer>
      <nav className="lp-next" aria-label="이어서 볼 개념">
        {next ? <Link to={`/learn/${next.id}`}>다음: {next.title}</Link> : <Link to="/learn">배우기 목록</Link>}
      </nav>
    </article>
  );
}

/** 금액, 기간, 수익률처럼 바꿔 보는 숫자 입력 한 줄 */
export function Knob({ label, value, onChange, min, max, step, unit }: {
  label: string; value: number; onChange: (v: number) => void; min: number; max: number; step: number; unit: string;
}) {
  const p = ((value - min) / (max - min)) * 100;
  return (
    <label className="lp-knob">
      <span>{label}<b>{value.toLocaleString("ko-KR")}{unit}</b></span>
      <input type="range" min={min} max={max} step={step} value={value} style={{ ["--p" as string]: `${p}%` }} onChange={(e) => onChange(Number(e.target.value))} aria-label={label} />
    </label>
  );
}
