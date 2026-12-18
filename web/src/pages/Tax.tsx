import { GoldCompare } from "../components/GoldCompare";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AmountInput } from "../components/AmountInput";
import { api } from "../lib/api";
import { PgPage } from "../poneglyph/PgPage";
import type { Page } from "../poneglyph/types";
import { wonCompact } from "../poneglyph/format";

type Profile = { year: number; birth_year: number | null; gross_salary: number | null; comprehensive_income: number | null; salary_only: boolean };
type Account = { id: number; name: string; broker: string; account_type: string; base_currency: string; opened_on: string | null; meta: { isa_variant?: string | null; contributions: Record<string, number> } };
type Sale = { date: string; name: string; quantity: number; proceeds_krw: number; cost_krw: number; gain_krw: number };
type Harvest = { name: string; quantity: number; value_krw: number; cost_krw: number; unrealized_krw: number };
type Placement = { asset: string; account: string; tax_class: string; general_tax: string; suggestion: string; reason: string; priority: number };
type Isa = { account_id: number; name: string; opened_on: string | null; maturity: string | null; variant: string; contributed_total: number; contribution_cap_now: number; contribution_room: number; profit: number; taxable_profit: number; value: number; tax_free_limit: number; tax_at_close: number; general_tax: number; saving_vs_general: number; pension_transfer_credit: number; maturity_action: string };
type Report = { year: number; overseas_sales: Sale[]; overseas_net: number; overseas_tax: number; harvest: Harvest[]; isa: Isa[]; placements: Placement[]; notes: string[] };
type Rules = { year: number; checked: string; meta: { fallback: boolean; file_year: number }; sections: { key: string; verified: string | boolean; values: Record<string, unknown>; note: string; sources: { name: string; url: string; level: string }[] }[] };

const won = (v: number | null | undefined) => (v === null || v === undefined ? "" : `${Math.round(v).toLocaleString("ko-KR")}원`);
const tone = (v: number) => (v > 0 ? "up" : v < 0 ? "down" : "");
const TAX_ACCOUNTS = ["isa", "irp", "pension_savings"];
const TYPE_KO: Record<string, string> = { isa: "ISA", irp: "IRP", pension_savings: "연금저축" };
const SECTION_KO: Record<string, string> = {
  pension: "연금 세액공제, 연금 수령", isa: "ISA", overseas_stock: "해외주식 양도세", domestic_stock: "국내 상장주식",
  dividend: "이자, 배당", etf: "국내 상장 ETF", crypto: "가상자산", bond_gold: "채권, 금", financial_investment_income_tax: "금융투자소득세",
};
const KEY_KO: Record<string, string> = {
  pension_savings_limit: "연금저축 공제 한도", combined_limit: "연금저축 + IRP 합산 한도", credit_rate_low_income: "공제율 (기준 이하)",
  credit_rate_high_income: "공제율 (기준 초과)", salary_threshold: "총급여 기준", comprehensive_income_threshold: "종합소득금액 기준",
  isa_rollover_extra_rate: "ISA 연금 이전 추가 공제율", isa_rollover_extra_limit: "ISA 연금 이전 추가 공제 한도",
  withdrawal_rate_under70: "연금소득세 (70세 미만)", withdrawal_rate_under80: "연금소득세 (80세 미만)", withdrawal_rate_over80: "연금소득세 (80세 이상)",
  withdrawal_separate_threshold: "사적연금 분리과세 기준", withdrawal_separate_rate: "초과 시 분리과세율", non_pension_withdrawal_rate: "연금외 수령 세율",
  annual_limit: "연 납입 한도", total_limit: "총 납입 한도", min_years: "의무가입 (년)", tax_free_general: "비과세 (일반형)",
  tax_free_low_income: "비과세 (서민형)", separate_tax_rate: "초과분 분리과세", low_income_salary: "서민형 총급여 기준",
  low_income_comprehensive: "서민형 종합소득 기준", productive_isa: "생산적금융 ISA (2027~)", basic_deduction: "기본공제", rate: "세율",
  spouse_gift_carryover_years: "증여 후 이월과세 (년)", note_2027: "2027 참고", major_holder_threshold: "대주주 기준 (종목당)",
  transaction_tax_kospi: "증권거래세 (코스피)", transaction_tax_kosdaq: "증권거래세 (코스닥)", withholding_rate: "원천징수",
  comprehensive_threshold: "금융소득종합과세 기준", high_dividend_separate: "고배당 분리과세", us_withholding: "미국 배당 원천징수",
  domestic_equity_gain_tax_free: "국내주식형 매매차익 비과세", other_rate: "기타 ETF 세율", taxed_from: "과세 시작",
  bond_interest_rate: "채권 이자 세율", bond_direct_gain_tax_free: "직접 보유 채권 매매차익 비과세", krx_gold_spot_tax_free: "KRX 금현물 매매차익 비과세",
  status: "상태", brackets: "구간", period: "적용 지급연도", note: "조건", tax_free: "비과세", allowed: "편입 가능",
};
const LEVEL_KO = (v: string | boolean) => (v === "official" || v === true ? "공식 출처 확인" : v === "secondary" ? "보조 출처 확인" : "미확인");

export default function Tax() {
  const thisYear = new Date().getFullYear();
  const [year, setYear] = useState(thisYear);
  const [page, setPage] = useState<Page | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    api<Report & { page: Page }>(`/tax/report?year=${year}&page=true`)
      .then((r) => { setPage(r.page); setReport(r); })
      .catch((e) => setError(e.message));
  }, [year]);
  useEffect(load, [load]);

  return (
    <section>
      <div className="row-between">
        <div>
          <h2>절세</h2>
          <p className="muted">올해 낼 세금과 남은 혜택. 12월 31일이 지나면 사라지는 것부터 확인</p>
        </div>
        <div className="seg">
          {[thisYear - 1, thisYear, thisYear + 1].map((y) => <button key={y} className={y === year ? "on" : ""} onClick={() => setYear(y)}>{y}년</button>)}
        </div>
      </div>
      {error && <div className="error">{error}</div>}
      {page ? <PgPage page={page} /> : <p className="muted">계산 중</p>}
      <ProfileForm year={year} onSaved={load} />
      <Contributions year={year} onSaved={load} />
      {report && <Overseas r={report} />}
      {report && <Placements rows={report.placements} />}
      {report && report.isa.length > 0 && <IsaDetail rows={report.isa} />}
      <div className="block"><h3>금에 투자한다면 어디서 사는 게 세금이 적은가</h3><p className="muted">금액, 기간, 가정 수익률을 바꾸면 세금과 수수료를 뺀 금액을 원 단위로 비교</p><GoldCompare /></div>
      <RulesTable year={year} />
    </section>
  );
}

function ProfileForm({ year, onSaved }: { year: number; onSaved: () => void }) {
  const [p, setP] = useState<Profile | null>(null);
  const [msg, setMsg] = useState("");
  useEffect(() => { api<Profile>(`/tax/profile?year=${year}`).then(setP); }, [year]);
  if (!p) return null;
  const n = (v: string) => (v === "" ? null : Number(v));
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setMsg("");
    await api("/tax/profile", { method: "PUT", json: p });
    setMsg("저장 완료"); onSaved();
  };
  return (
    <form className="block" onSubmit={save}>
      <h3>1. 내 정보 ({year}년)</h3>
      <p className="muted">연금 공제율(16.5% 또는 13.2%)과 ISA 서민형 여부 판단에 사용. 본인 계정에만 저장</p>
      <table className="form-table">
        <tbody>
          <tr><th>출생 연도</th><td><input type="number" value={p.birth_year ?? ""} onChange={(e) => setP({ ...p, birth_year: n(e.target.value) })} placeholder="예: 1998" /></td>
              <th>소득 구성</th><td><select value={p.salary_only ? "1" : "0"} onChange={(e) => setP({ ...p, salary_only: e.target.value === "1" })}><option value="1">근로소득만</option><option value="0">근로소득 외 소득 있음</option></select></td></tr>
          <tr><th>총급여</th><td><AmountInput value={p.gross_salary ?? 0} onChange={(v) => setP({ ...p, gross_salary: v || null })} /><p className="hint">연봉에서 비과세 수당 제외 (원천징수영수증의 총급여)</p></td>
              <th>종합소득금액</th><td>{p.salary_only ? <span className="muted">근로소득만 있으면 입력 안 해도 됨</span> : <AmountInput value={p.comprehensive_income ?? 0} onChange={(v) => setP({ ...p, comprehensive_income: v || null })} />}</td></tr>
        </tbody>
      </table>
      <div className="toolbar"><button>저장</button>{msg && <span className="muted">{msg}</span>}</div>
    </form>
  );
}

function Contributions({ year, onSaved }: { year: number; onSaved: () => void }) {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [draft, setDraft] = useState<Record<number, { opened_on: string; variant: string; amount: string }>>({});
  const [msg, setMsg] = useState("");
  useEffect(() => {
    api<Account[]>("/accounts").then((all) => {
      const mine = all.filter((a) => TAX_ACCOUNTS.includes(a.account_type));
      setAccounts(mine);
      setDraft(Object.fromEntries(mine.map((a) => [a.id, {
        opened_on: a.opened_on ?? "", variant: a.meta.isa_variant ?? "", amount: a.meta.contributions[String(year)] ? String(a.meta.contributions[String(year)]) : "",
      }])));
    });
  }, [year]);
  if (!accounts.length) return (
    <div className="block"><h3>2. 절세 계좌 납입</h3><p className="muted">ISA, IRP, 연금저축 계좌가 없음. '계좌, 거래' 메뉴에서 계좌 유형을 지정해 만들면 여기서 납입액을 입력</p></div>
  );
  const save = async (a: Account) => {
    const d = draft[a.id];
    const contributions = { ...a.meta.contributions };
    if (d.amount === "") delete contributions[String(year)]; else contributions[String(year)] = Number(d.amount);
    await api(`/accounts/${a.id}`, { method: "PATCH", json: {
      opened_on: d.opened_on || null, meta: { isa_variant: a.account_type === "isa" ? (d.variant || null) : null, contributions },
    } });
    setMsg(`${a.name} 저장 완료`); onSaved();
  };
  return (
    <div className="block">
      <h3>2. 절세 계좌 납입 ({year}년)</h3>
      <p className="muted">증권사 앱의 '올해 납입액'을 입력. 거래 원장에는 입금 기록이 없어서 직접 입력 필요</p>
      <div className="table-wrap"><table className="stats">
        <thead><tr><th>계좌</th><th>유형</th><th>개설일</th><th>ISA 유형</th><th>{year}년 납입액</th><th></th></tr></thead>
        <tbody>{accounts.map((a) => {
          const d = draft[a.id] ?? { opened_on: "", variant: "", amount: "" };
          const set = (k: keyof typeof d) => (e: { target: { value: string } }) => setDraft({ ...draft, [a.id]: { ...d, [k]: e.target.value } });
          return (
            <tr key={a.id}>
              <td>{a.name}</td><td>{TYPE_KO[a.account_type]}</td>
              <td><input type="date" value={d.opened_on} onChange={set("opened_on")} /></td>
              <td>{a.account_type === "isa" ? (
                <select value={d.variant} onChange={set("variant")}><option value="">자동 (총급여로 판단)</option><option value="general">일반형</option><option value="low_income">서민형, 농어민형</option></select>
              ) : <span className="muted">해당 없음</span>}</td>
              <td><AmountInput value={Number(d.amount) || 0} onChange={(v) => set("amount")({ target: { value: String(v) } })} width={130} /></td>
              <td><button className="link" onClick={() => save(a)}>저장</button></td>
            </tr>
          );
        })}</tbody>
      </table></div>
      {msg && <p className="muted">{msg}</p>}
    </div>
  );
}

function Overseas({ r }: { r: Report }) {
  return (
    <div className="block">
      <h3>3. 해외주식 양도세 ({r.year}년)</h3>
      <p className="muted">일반 계좌의 해외 직접 투자만. 선입선출, 거래일 환율 기준 (신고는 결제일 기준환율이라 증권사 내역과 조금 다를 수 있음)</p>
      {r.overseas_sales.length ? (
        <div className="table-wrap"><table className="stats wide">
          <thead><tr><th>매도일</th><th>종목</th><th className="num">수량</th><th className="num">양도가액</th><th className="num">취득가액</th><th className="num">양도차익</th></tr></thead>
          <tbody>{r.overseas_sales.map((s, i) => (
            <tr key={i}><td>{s.date}</td><td className="wrap">{s.name}</td><td className="num">{s.quantity}</td><td className="num">{won(s.proceeds_krw)}</td><td className="num">{won(s.cost_krw)}</td><td className={`num ${tone(s.gain_krw)}`}>{won(s.gain_krw)}</td></tr>
          ))}</tbody>
          <tfoot><tr><td colSpan={5}>합계 (손익 통산), 예상 세금 {won(r.overseas_tax)}</td><td className={`num ${tone(r.overseas_net)}`}>{won(r.overseas_net)}</td></tr></tfoot>
        </table></div>
      ) : <p className="muted">올해 매도 내역 없음</p>}
      {r.harvest.length > 0 && (
        <>
          <h3 style={{ marginTop: 18 }}>연말 매도 시뮬레이션 (보유 중인 해외 직접 투자)</h3>
          <p className="muted">공제(연 250만)가 남으면 이익 종목을 팔고 다시 사서 원가를 올리고, 이미 넘었으면 손실 종목으로 손익 통산. 매매 수수료와 환전 비용 고려</p>
          <div className="table-wrap"><table className="stats">
            <thead><tr><th>종목</th><th className="num">수량</th><th className="num">평가액</th><th className="num">원가 (선입선출)</th><th className="num">미실현 손익</th></tr></thead>
            <tbody>{r.harvest.map((h, i) => (
              <tr key={i}><td>{h.name}</td><td className="num">{h.quantity}</td><td className="num">{won(h.value_krw)}</td><td className="num">{won(h.cost_krw)}</td><td className={`num ${tone(h.unrealized_krw)}`}>{won(h.unrealized_krw)}</td></tr>
            ))}</tbody>
          </table></div>
        </>
      )}
    </div>
  );
}

function Placements({ rows }: { rows: Placement[] }) {
  if (!rows.length) return null;
  return (
    <div className="block">
      <h3>4. 계좌 배치 제안</h3>
      <p className="muted">같은 자산도 어느 계좌에 두느냐에 따라 세금이 다름. 위에서부터 효과가 큰 순</p>
      <div className="table-wrap"><table className="stats wide">
        <thead><tr><th>종목</th><th>지금 계좌</th><th>과세 구분</th><th>일반 계좌 기준 과세</th><th>제안</th><th>이유</th></tr></thead>
        <tbody>{rows.map((p, i) => (
          <tr key={i}><td className="wrap">{p.asset}</td><td>{p.account}</td><td>{p.tax_class}</td><td className="wrap muted">{p.general_tax}</td>
            <td className={p.priority === 1 ? "up" : ""}><b>{p.suggestion}</b></td><td className="wrap">{p.reason}</td></tr>
        ))}</tbody>
      </table></div>
    </div>
  );
}

function IsaDetail({ rows }: { rows: Isa[] }) {
  return (
    <div className="block">
      <h3>5. ISA 상세</h3>
      <div className="table-wrap"><table className="stats wide">
        <thead><tr><th>계좌</th><th>유형</th><th>만기 (의무기간)</th><th className="num">누적 납입 / 한도</th><th className="num">계좌 수익</th><th className="num">한도에 잡히는 이익</th><th className="num">비과세 한도</th><th className="num">해지 시 세금</th><th className="num">일반 계좌였다면</th><th className="num">연금 이전 추가 공제</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.account_id}>
            <td>{r.name}</td><td>{r.variant === "low_income" ? "서민형" : "일반형"}</td><td>{r.maturity ?? "개설일 입력 필요"}</td>
            <td className="num">{wonCompact(r.contributed_total)} / {wonCompact(r.contribution_cap_now)}</td>
            <td className={`num ${tone(r.profit)}`}>{won(r.profit)}</td><td className="num">{won(r.taxable_profit)}</td><td className="num">{won(r.tax_free_limit)}</td>
            <td className="num">{won(r.tax_at_close)}</td><td className="num">{won(r.general_tax)}</td><td className="num">{won(r.pension_transfer_credit)}</td>
          </tr>
        ))}</tbody>
      </table></div>
      <p className="muted">국내 상장주식 매매차익은 원래 비과세라 한도에서 빠지고, 순손실이면 차감. 국내주식형 ETF 손실은 증권사마다 안내가 달라 차감하지 않음</p>
      {rows.map((r) => r.maturity_action && <p key={r.account_id} className="muted">{r.name}: {r.maturity_action}</p>)}
    </div>
  );
}

function RulesTable({ year }: { year: number }) {
  const [rules, setRules] = useState<Rules | null>(null);
  useEffect(() => { api<Rules>(`/tax/rules?year=${year}`).then(setRules); }, [year]);
  if (!rules) return null;
  const fmtVal = (v: unknown, key = ""): string => {
    if (key === "period" && Array.isArray(v)) return `${v[0]}~${v[1]}년`;
    if (key === "brackets" && Array.isArray(v)) {
      return (v as [number | null, number][]).map(([lim, r]) => `${lim === null ? "초과" : `${wonCompact(lim)} 이하`} ${(r * 100).toFixed(0)}%`).join(", ") + " (국세)";
    }
    if (typeof v === "number" && Number.isInteger(v) && v >= 1900 && v <= 2100 && /year|period/.test(key)) return String(v);
    if (typeof v === "number") return v < 1 ? `${(v * 100).toFixed(2).replace(/\.?0+$/, "")}%` : v.toLocaleString("ko-KR");
    if (Array.isArray(v)) return v.map((x) => fmtVal(x)).join(", ");
    if (v && typeof v === "object") return Object.entries(v).map(([k, x]) => `${KEY_KO[k] ?? k} ${fmtVal(x, k)}`).join(", ");
    if (v === true) return "예";
    if (v === false) return "아니오";
    return String(v);
  };
  return (
    <details className="block">
      <summary><h3 style={{ display: "inline" }}>6. 세법 기준 ({rules.year}년 파일, 확인일 {rules.checked})</h3></summary>
      {rules.meta.fallback && <p className="muted">{year}년 파일이 없어 {rules.meta.file_year}년 기준 사용</p>}
      <div className="table-wrap"><table className="stats wide">
        <thead><tr><th>항목</th><th>확인 수준</th><th>수치</th><th>출처</th></tr></thead>
        <tbody>{rules.sections.map((s) => (
          <tr key={s.key}>
            <td>{SECTION_KO[s.key] ?? s.key}</td>
            <td className={s.verified === "official" ? "" : "muted"}>{LEVEL_KO(s.verified)}</td>
            <td className="wrap rules-values">{Object.entries(s.values).map(([k, v]) => <div key={k}><span className="muted">{KEY_KO[k] ?? k}</span> {fmtVal(v, k)}</div>)}{s.note && <div className="muted">{s.note}</div>}</td>
            <td className="wrap">{s.sources.map((src, i) => <div key={i}>{src.url ? <a href={src.url} target="_blank" rel="noreferrer">{src.name}</a> : src.name}</div>)}</td>
          </tr>
        ))}</tbody>
      </table></div>
    </details>
  );
}
