import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Knob, LearnPage } from "../../components/LearnPage";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { wonCompact } from "../../poneglyph/format";

type Mix = { total: number; sums: Record<string, number>; rows: { name: string; kind: string; value: number }[]; limit: number;
  risky_min: number; risky_max: number; status: string; room?: number; checked: boolean };
const KIND: Record<string, string> = { safe: "안전 (예금 등)", likely_safe: "안전일 가능성 높음", check: "증권사 분류 확인", risky: "위험자산", not_allowed: "IRP 에서 못 삼" };
const p0 = (v: number) => `${Math.round(v * 100)}%`;

function Mine() {
  const { user } = useAuth();
  const [m, setM] = useState<Mix | null>(null);
  useEffect(() => { if (user) api<Mix>("/macro/irp-mix").then(setM, () => {}); }, [user]);
  if (!user) return <p className="muted"><Link to="/login">로그인</Link>하면 내 IRP 에 담긴 종목으로 위험자산 비율을 어림해 봄</p>;
  if (!m) return null;
  if (m.status === "empty") return <p className="muted">IRP 계좌의 보유 종목이 없음. <Link to="/portfolio">계좌, 거래</Link>에서 IRP 종류로 계좌를 만들고 거래를 넣으면 계산됨</p>;
  const say = m.status === "over" ? "70%를 넘은 것으로 보임" : m.status === "maybe_over" ? "분류에 따라 70%를 넘을 수 있음" : "70% 안";
  return (
    <div className="irp-mine">
      <p className="lp-say">내 IRP 위험자산 비율 <b>{m.risky_min === m.risky_max ? p0(m.risky_min) : `${p0(m.risky_min)}~${p0(m.risky_max)}`}</b>: {say}</p>
      <table className="lp-table"><tbody>{m.rows.map((r) => <tr key={r.name}><td>{r.name}</td><td>{KIND[r.kind]}</td><td>{wonCompact(r.value)}</td></tr>)}</tbody></table>
      <p className="hint">이름과 자산 종류로 나눈 어림. 실제 위험, 안전 구분은 증권사 앱의 상품 정보가 기준</p>
    </div>
  );
}

function Example() {
  const [total, setTotal] = useState(1000);
  const [risky, setRisky] = useState(800);
  const lim = total * 0.7, share = risky / total;
  return (
    <>
      <Knob label="IRP 전체 적립금" value={total} onChange={(v) => { setTotal(v); setRisky(Math.min(risky, v)); }} min={100} max={5000} step={100} unit="만원" />
      <Knob label="그중 주식형 ETF 등 위험자산" value={risky} onChange={setRisky} min={0} max={total} step={50} unit="만원" />
      <div className="lp-split">
        <div><span>위험자산 비율</span><b className={share > 0.7 ? "up" : ""}>{p0(share)}</b></div>
        <div><span>위험자산 한도</span><b>{Math.round(lim).toLocaleString("ko-KR")}만원</b></div>
        <div><span>{share > 0.7 ? "새로 살 때 막힘" : "더 담을 수 있음"}</span><b>{Math.abs(Math.round(lim - risky)).toLocaleString("ko-KR")}만원</b></div>
      </div>
      <p className="hint">한도를 넘으면 위험자산을 더 살 수 없음. 가격이 올라서 70%를 넘게 된 것은 바로 팔지 않아도 되는 경우가 많지만, 증권사 안내를 확인</p>
    </>
  );
}

export default function IrpBond() {
  return (
    <LearnPage
      id="irp-bond"
      one="IRP 는 적립금의 70%까지만 주식형 같은 위험자산에 넣을 수 있고, 나머지 30% 이상은 예금이나 채권형 같은 안전자산으로 둬야 함"
      figure={<Mine />}
      mine={<>
        <p>안전자산에 들어가는 것: 예금 같은 원리금보장상품, 주식이 50% 미만인 채권형 펀드와 ETF, MMF, 기준을 맞춘 TDF 등. 상장 주식을 직접 사는 것, 레버리지와 인버스 ETF 는 IRP 에서 안 됨</p>
        <p>국내 상장 미국 채권 ETF 중 환헤지가 없는 것은 위험자산으로 분류되는 경우가 많아, 이름만 보고 안전자산으로 넣었다가 한도에 걸리기도 함</p>
      </>}
      example={<Example />}
      traps={[
        <><b>채권형이라고 모두 안전자산은 아님.</b> 해외 채권, 주식 비중이 50% 이상인 혼합형은 위험자산일 수 있음. 증권사 앱에서 상품마다 표시됨</>,
        <><b>연금저축은 이 규칙이 없음.</b> 연금저축펀드는 위험자산 100%도 가능. 70% 규칙은 IRP 와 회사 DC 형 퇴직연금에 적용</>,
        <>2026년 10월 IRP 운용 규제 완화 발표가 있었지만 이 글을 쓴 날 기준 시행된 법령에는 아직 반영되지 않았음</>,
      ]}
      sources={[{ name: "근로자퇴직급여 보장법 시행규칙 제10조 (시행 2022-07-12)", url: "https://www.law.go.kr/법령/근로자퇴직급여보장법시행규칙/제10조" }, { name: "퇴직연금감독규정 제9조, 제11조 (2023-11-16)", url: "https://www.law.go.kr/행정규칙/퇴직연금감독규정" }]}
      asof="2026-12-18"
      pending={["가격이 올라 70%를 넘은 경우의 처리"]}
    />
  );
}
