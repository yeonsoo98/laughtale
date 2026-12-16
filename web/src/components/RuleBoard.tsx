import { useState, type CSSProperties, type ReactNode } from "react";
import { bandName, bandOf, pct, useBoard, type Band } from "../lib/board";
import { wonCompact } from "../poneglyph/format";

/** 휴대폰 폭에서도 여섯 칸이 들어가는 짧은 이름: 천만 단위 */
const short = (b: Band) => {
  const k = (v: number) => String(v / 10_000_000);
  return b.hi === null ? `${k(b.lo)}천 넘음` : b.lo === 0 ? `${k(b.hi)}천 이하` : `${k(b.lo)}~${k(b.hi)}천`;
};
/** 이웃한 같은 값을 한 칸으로 합침 */
function runs<T>(xs: T[]): { v: T; n: number; at: number }[] {
  const out: { v: T; n: number; at: number }[] = [];
  xs.forEach((v, i) => { const last = out.at(-1); if (last && last.v === v) last.n++; else out.push({ v, n: 1, at: i }); });
  return out;
}

const Pending = () => <em className="rb-pending" title="공식 원문을 아직 확인하지 못한 값">확인 중</em>;

/** 연봉 구간별 혜택과 계좌별 기준을 한 장으로. 모든 숫자는 세법 기준표(/public/accounts)에서 */
export function RuleBoard({ salary, cta }: { salary?: number; cta?: ReactNode }) {
  const { board: d, error } = useBoard();
  const [picked, setPicked] = useState<number | null>(null);
  if (error) return <div className="error">{error}</div>;
  if (!d) return <div className="skel" style={{ height: 720 }} role="status" aria-label="계좌 기준 불러오는 중" />;
  const sel = picked ?? bandOf(d.bands, salary || 35_000_000), b = d.bands[sel];
  const top = Math.max(...d.bands.map((x) => x.refund));
  const on = (i: number) => (i === sel ? "on" : undefined);
  const span = (r: { at: number; n: number }) => (sel >= r.at && sel < r.at + r.n ? "on" : undefined);
  const { pension: p, isa, irp } = d, scale = Math.max(p.pay_limit, isa.year_limit);
  const bar = (v: number): CSSProperties => ({ width: `${(v / scale) * 100}%` });
  const full = b.useful_monthly * 12 >= p.combined_limit;

  return (
    <div className="rb">
      <div className="table-wrap">
        <table className="rb-map">
          <caption>연봉을 누르면 내 기준으로 바뀜</caption>
          <thead><tr>{d.bands.map((x, i) => <th key={x.lo} scope="col" className={on(i)}><button type="button" aria-pressed={i === sel} aria-label={`연봉 ${bandName(x)}`} onClick={() => setPicked(i)}><span className="rb-long">{bandName(x)}</span><span className="rb-short">{short(x)}</span></button></th>)}</tr></thead>
          <tbody>
            <tr className="rb-name"><th colSpan={6} scope="rowgroup">연금저축과 IRP로 1년에 돌려받는 세금 <small>구간 가운데 연봉, 환급이 멈출 때까지 넣은 경우</small>{!d.tax_checked && <Pending />}</th></tr>
            <tr className="rb-bars">{d.bands.map((x, i) => <td key={x.lo} className={on(i)}><b>{wonCompact(x.refund).replace("원", "")}</b><i style={{ height: 14 + (x.refund / top) * 92 }} /></td>)}</tr>
            <tr className="rb-name"><th colSpan={6} scope="rowgroup">그만큼 받으려면 매달 넣을 돈</th></tr>
            <tr className="rb-val">{d.bands.map((x, i) => <td key={x.lo} className={on(i)}>{wonCompact(x.useful_monthly).replace("원", "")}</td>)}</tr>
            <tr className="rb-name"><th colSpan={6} scope="rowgroup">넣은 돈에서 돌려받는 비율</th></tr>
            <tr className="rb-run">{runs(d.bands.map((x) => x.rate)).map((r) => <td key={r.at} colSpan={r.n} className={span(r)}><span>{pct(r.v)}</span></td>)}</tr>
            <tr className="rb-name"><th colSpan={6} scope="rowgroup">ISA에서 세금 없이 벌 수 있는 이익 <small>직전 연도 소득 기준</small></th></tr>
            <tr className="rb-run">{runs(d.bands.map((x) => x.isa_free)).map((r) => <td key={r.at} colSpan={r.n} className={span(r)}><span>{wonCompact(r.v)}</span></td>)}</tr>
          </tbody>
        </table>
      </div>

      <div className="rb-say" aria-live="polite">
        <p><small>연봉 {bandName(b)}원이면</small>
          연금 계좌에 월 <b>{wonCompact(b.useful_monthly)}</b>까지 넣을 때 1년에 약 <b>{wonCompact(b.refund)}</b>을 돌려받고, ISA에서는 이익 <b>{wonCompact(b.isa_free)}</b>까지 세금 0원</p>
        <p className="muted">{full ? `월 ${wonCompact(p.combined_limit / 12)}이 법으로 정한 최대. 연금저축 ${wonCompact(p.credit_limit / 12)} + IRP ${wonCompact((p.combined_limit - p.credit_limit) / 12)}`
          : "낼 세금이 적어 그 위로는 더 넣어도 환급이 늘지 않음. 남는 돈은 중간에 꺼낼 수 있는 ISA가 편함"}</p>
        {cta}
      </div>

      <div className="rb-acc" role="table" aria-label="연금저축, IRP, ISA 비교">
        <div className="rb-head" role="row">
          <div role="columnheader"><b>연금저축</b><span>노후에 받는 돈</span></div>
          <div role="columnheader"><b>IRP</b><span>연금저축 다음 칸</span></div>
          <div role="columnheader"><b>ISA</b><span>3년 이상 모을 돈</span></div>
        </div>
        <Row name="무엇이 이득">
          <><b>넣을 때</b> 낸 세금의 일부를 돌려받음<strong>{pct(b.rate)}</strong></>
          <><b>넣을 때</b> 낸 세금의 일부를 돌려받음<strong>{pct(b.rate)}</strong></>
          <><b>벌 때</b> 이익에 세금이 없음<strong>{wonCompact(b.isa_free)}</strong>넘는 이익은 {pct(isa.rate)}만</>
        </Row>
        <Row name="1년에 넣을 수 있는 돈" hint="진한 칸은 환급 대상">
          <Fill a={bar(p.credit_limit)} b={bar(p.pay_limit)}><b>{wonCompact(p.credit_limit)}</b>까지 환급 (월 {wonCompact(p.credit_limit / 12)})</Fill>
          <Fill a={bar(p.combined_limit)} b={bar(p.pay_limit)}>연금저축과 합쳐 <b>{wonCompact(p.combined_limit)}</b>까지 환급. 둘을 합쳐 {wonCompact(p.pay_limit)}까지 넣을 수 있음</Fill>
          <Fill b={bar(isa.year_limit)}><b>{wonCompact(isa.year_limit)}</b>까지. 모두 합쳐 {wonCompact(isa.total_limit)}, 안 쓴 한도는 다음 해로</Fill>
        </Row>
        <Row name="언제 찾을 수 있나">
          <Wait w={100}><b>{p.age}세</b>부터 연금으로. 가입하고 {p.years}년 지나야 함</Wait>
          <Wait w={100}><b>{p.age}세</b>부터 연금으로. 가입하고 {p.years}년 지나야 함</Wait>
          <Wait w={14}><b>{isa.years}년</b> 뒤. 내가 넣은 원금은 그 전에도 가능</Wait>
        </Row>
        <Row name="중간에 꺼내면">
          <>꺼낼 수는 있지만 환급받은 돈과 이익에 <b>세금 {pct(p.early_rate)}</b></>
          <>집, 전세금, 긴 치료처럼 <b>정해진 이유만</b> 일부 가능. 아니면 전체 해지</>
          <>원금까지는 <b>불이익 없음</b>. 이익까지 꺼내면 세금 혜택 반납</>
        </Row>
        <Row name="담을 수 있는 것">
          <>펀드, 국내에 상장된 ETF</>
          <>펀드, ETF, 예금. 주식형은 {pct(irp.risky_limit)}까지{!irp.risky_checked && <> <Pending /></>}</>
          <>국내 주식, ETF, 펀드, 예금. 미국 주식 직접 구매는 안 됨</>
        </Row>
      </div>
      <div className="hint">{d.year}년 기준, {d.checked} 확인. 환급액은 혼자 사는 직장인 기준 어림값이고 카드, 보험, 월세 공제가 있으면 줄어듦
        <details><summary>근거 보기</summary>{d.sources.filter((s, i, a) => a.findIndex((t) => t.url === s.url) === i).map((s, i) => <span key={s.url}>{i > 0 && ", "}<a href={s.url} target="_blank" rel="noreferrer">{s.name}</a></span>)}</details></div>
    </div>
  );
}

function Row({ name, hint, children }: { name: string; hint?: string; children: ReactNode[] }) {
  return <div className="rb-row" role="rowgroup"><h4>{name}{hint && <small>{hint}</small>}</h4><div role="row">{children.map((c, i) => <div key={i} role="cell">{c}</div>)}</div></div>;
}
function Fill({ a, b, children }: { a?: CSSProperties; b: CSSProperties; children: ReactNode }) {
  return <><i className="rb-track" aria-hidden="true"><u style={b} />{a && <s style={a} />}</i>{children}</>;
}
function Wait({ w, children }: { w: number; children: ReactNode }) {
  return <><i className="rb-wait" aria-hidden="true"><u style={{ width: `${w}%` }} /><s style={{ left: `${w}%` }} /></i>{children}</>;
}
