import { Fragment, useMemo, type ReactNode } from "react";
import type { Chart, Page, Table } from "./types";
import { fmt, toneOf } from "./format";
import { LineChart } from "../components/PriceChart";
import { help } from "../lib/glossary";

/** Poneglyph 한 장 렌더러. 어떤 자료의 명세든 같은 모양으로 그림. */
/** onRowClick: 표의 행을 누를 때 (예: 관심 종목 → 차트). 행에 key 가 있어야 함 */
export function PgPage({ page, actions, onRowClick }: { page: Page; actions?: ReactNode; onRowClick?: (row: Record<string, unknown>) => void }) {
  return (
    <article className="pg">
      <header className="pg-head">
        <div>
          <h2>{page.title}</h2>
          <p className="muted">{page.asof} 기준{page.subtitle ? `, ${page.subtitle}` : ""}</p>
        </div>
        {actions && <div className="pg-actions">{actions}</div>}
      </header>
      <div className="pg-top">
        <Lead page={page} />
        {page.empty && <p className="pg-empty">{page.empty}</p>}
        {page.insights.length > 0 && (
          <ul className="pg-insights">{page.insights.map((s, i) => <li key={i}>{s}</li>)}</ul>
        )}
      </div>
      {page.table && <PgTable t={page.table} onRowClick={onRowClick} />}
      {page.charts.length > 0 && (
        <div className="pg-charts">{page.charts.map((c, i) => <PgChart key={i} c={c} />)}</div>
      )}
      {page.sources.length > 0 && (
        <footer className="pg-sources">
          출처: {page.sources.map((s, i) => <span key={i}>{i > 0 && " / "}{s.name}{s.method ? ` (${s.method})` : ""}</span>)}
        </footer>
      )}
    </article>
  );
}

function Lead({ page }: { page: Page }) {
  const figs = Object.fromEntries(page.figures.map((f) => [f.key, f]));
  const parts = page.lead.split(/(\{[a-z_0-9]+\})/g);
  return (
    <p className="pg-lead">
      {parts.map((p, i) => {
        const m = p.match(/^\{([a-z_0-9]+)\}$/);
        const f = m && figs[m[1]];
        if (!f) return <Fragment key={i}>{p}</Fragment>;
        return <b key={i} className={f.tone === "neutral" ? "" : f.tone} title={help(f.label) ? `${f.label}: ${help(f.label)}` : f.label}>{fmt(f.value, f.format, true)}</b>;
      })}
    </p>
  );
}

function PgTable({ t, onRowClick }: { t: Table; onRowClick?: (row: Record<string, unknown>) => void }) {
  const barCols = t.columns.filter((c) => c.bar);
  const ext = Object.fromEntries(barCols.map((c) => [c.key, Math.max(1e-9, ...t.rows.map((r) => Math.abs(Number(r[c.key]) || 0)))]));
  const cell = (row: Record<string, unknown>, c: Table["columns"][number], isTotal = false) => {
    const v = row[c.key];
    const cls = [c.format !== "text" ? "num" : "", c.tone_by_sign ? toneOf(v) : ""].join(" ");
    if (c.bar && typeof v === "number" && !isTotal) {
      const w = (Math.abs(v) / ext[c.key]) * 40;
      return (
        <td key={c.key} className={cls}>
          <span className="pg-cellbar">
            <svg width="84" height="10" aria-hidden="true">
              <line x1="42" x2="42" y1="0" y2="10" className="pg-zero" />
              <rect x={v >= 0 ? 42 : 42 - w} y="1" width={w} height="8" rx="2" className={v >= 0 ? "pg-bar-up" : "pg-bar-down"} />
            </svg>
            {fmt(v, c.format)}
          </span>
        </td>
      );
    }
    const wrap = c.format === "text" && t.columns[0].key !== c.key ? " wrap" : "";
    return <td key={c.key} className={cls + wrap}>{fmt(v, c.format)}</td>;
  };
  return (
    <section className="pg-block">
      <h3>{t.title}</h3>
      {t.note && <p className="muted">{t.note}</p>}
      <div className="table-wrap">
        <table className="stats wide">
          <thead><tr>{t.columns.map((c) => {
            const h = help(c.label);
            return <th key={c.key} className={[c.format !== "text" ? "num" : "", h ? "has-help" : ""].join(" ")} title={h}>{c.label}</th>;
          })}</tr></thead>
          <tbody>{t.rows.map((r, i) => {
            const click = onRowClick && r.key ? () => onRowClick(r) : undefined;
            return <tr key={i} className={click ? "clickable" : ""} onClick={click} title={click ? "눌러서 차트 보기" : undefined}>{t.columns.map((c) => cell(r, c))}</tr>;
          })}</tbody>
          {t.total && <tfoot><tr>{t.columns.map((c) => cell(t.total!, c, true))}</tr></tfoot>}
        </table>
      </div>
    </section>
  );
}

function PgChart({ c }: { c: Chart }) {
  const lines = useMemo(() => (c.kind === "line" ? lineSeries(c) : []), [c]);
  return (
    <section className="pg-block pg-chart">
      <h3>{c.title}</h3>
      {c.note && <p className="muted">{c.note}</p>}
      {c.kind === "hbar" ? <HBar c={c} /> :
       c.kind === "line" ? <><LineLegend lines={lines} /><LineChart height={290} series={lines} /></> :
       c.kind === "heatmap" ? <Heatmap c={c} /> :
       <p className="muted">{c.kind} 차트는 아직 렌더러에 없음</p>}
    </section>
  );
}

function HBar({ c }: { c: Chart }) {
  // 비율(pct)은 100% 기준으로 그림 (가장 큰 값이 꽉 차 보이는 착시 방지), 100%를 넘으면 그 값 기준
  const peak = Math.max(1e-9, ...c.data.map((d) => Math.abs(d.value)));
  const max = c.format === "pct" ? Math.max(100, peak) : peak;
  // 수익률이나 음수가 섞인 값: 양수 빨강, 음수 파랑
  const signed = c.format === "signed_pct" || c.data.some((d) => d.value < 0);
  return (
    <table className="pg-hbar">
      <tbody>
        {c.data.map((d, i) => (
          <tr key={i}>
            <th>{d.label}</th>
            <td><span className={`pg-hbar-fill${signed ? (d.value < 0 ? " neg" : " pos") : ""}`} style={{ width: `${(Math.abs(d.value) / max) * 100}%` }} /></td>
            <td className={`num ${signed ? toneOf(d.value) : ""}`}>{fmt(d.value, c.format)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** 시리즈 색. 빨강과 파랑은 등락 전용이라 쓰지 않음 */
export const SERIES = ["#0a6b4f", "#a3abb6", "#e09f1f", "#7a5cc0", "#25a5b5", "#4a5462"];

function LineLegend({ lines }: { lines: { name: string; color: string }[] }) {
  return (
    <p className="pg-legend">
      {lines.map((l) => <span key={l.name}><i style={{ background: l.color }} />{l.name}</span>)}
    </p>
  );
}
export function lineSeries(c: Chart) {
  const names = [...new Set(c.data.map((d) => d.series as string))];
  return names.map((n, i) => ({ name: n, color: SERIES[i % SERIES.length], points: c.data.filter((d) => d.series === n).map((d) => ({ date: d.date, value: d.value })) }));
}

/** 행 x 열 값 표. ref(기준값)보다 크면 빨강, 작으면 파랑, 차이가 클수록 진하게. 실제 표라 값 복사, 수정이 쉬움 */
function Heatmap({ c }: { c: Chart }) {
  const rows = [...new Set(c.data.map((d) => d.row as string))];
  const cols = [...new Set(c.data.map((d) => d.col as string))];
  const val = (r: string, k: string) => c.data.find((d) => d.row === r && d.col === k)?.value as number | null | undefined;
  const nums = c.data.map((d) => d.value).filter((v): v is number => typeof v === "number");
  const ref = c.ref ?? (nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : 0);
  const span = Math.max(1e-9, ...nums.map((v) => Math.abs(v - ref)));
  const bg = (v: number | null | undefined) => {
    if (typeof v !== "number") return undefined;
    const t = Math.min(1, Math.abs(v - ref) / span) * 0.55;
    return v >= ref ? `rgba(224, 57, 62, ${t})` : `rgba(43, 98, 221, ${t})`;
  };
  const mid = (xs: string[]) => xs[Math.floor(xs.length / 2)];
  return (
    <table className="stats pg-heat">
      <thead><tr><th></th>{cols.map((k) => <th key={k} className="num">{k}</th>)}</tr></thead>
      <tbody>{rows.map((r) => (
        <tr key={r}><th>{r}</th>{cols.map((k) => {
          const v = val(r, k);
          return <td key={k} className={`num${r === mid(rows) && k === mid(cols) ? " pg-heat-base" : ""}`} style={{ background: bg(v) }}>{typeof v === "number" ? fmt(v, c.format) : ""}</td>;
        })}</tr>
      ))}</tbody>
    </table>
  );
}
