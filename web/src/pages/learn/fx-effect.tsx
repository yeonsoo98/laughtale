import { useState } from "react";
import { Link } from "react-router-dom";
import { Knob, LearnPage } from "../../components/LearnPage";
import { pctS, tone, useHedge, type Hedge } from "../../lib/fxdata";
import { wonCompact } from "../../poneglyph/format";

/** 기간별 달러 수익률과 원화 수익률 막대 (실제 시세) */
function Bars({ d }: { d: Hedge }) {
  const max = Math.max(...d.rows.flatMap((r) => [Math.abs(r.usd), Math.abs(r.krw)]), 0.01);
  const w = (v: number) => `${(Math.abs(v) / max) * 100}%`;
  return (
    <div className="fx-bars">
      {d.rows.map((r) => (
        <div key={r.years} className="fx-bar">
          <span className="fx-y">최근 {r.years}년</span>
          <div><i className="usd" style={{ width: w(r.usd) }} /><b>달러로 {pctS(r.usd, 0)}</b></div>
          <div><i className="krw" style={{ width: w(r.krw) }} /><b>원화로 {pctS(r.krw, 0)}</b></div>
          <em className={tone(r.fx)}>환율 몫 {pctS(r.fx, 0)}</em>
        </div>
      ))}
      <p className="hint">{d.name}, 배당 다시 투자, {d.asof} 기준. 환율: {d.fx_source}</p>
    </div>
  );
}

/** 산 금액, 주가 변화, 환율 변화 → 가격 몫과 환율 몫 (서버 core/returns.split_fx 와 같은 식) */
function Split() {
  const [krw, setKrw] = useState(1_000_000);
  const [fx0, setFx0] = useState(1300);
  const [px, setPx] = useState(10);
  const [fx1, setFx1] = useState(1400);
  const usd = krw / fx0, value = usd * (1 + px / 100);
  const price = (value - usd) * fx0, fx = value * (fx1 - fx0), total = price + fx;
  return (
    <>
      <Knob label="산 금액" value={krw} onChange={setKrw} min={100_000} max={10_000_000} step={100_000} unit="원" />
      <Knob label="살 때 환율" value={fx0} onChange={setFx0} min={1000} max={1600} step={10} unit="원" />
      <Knob label="주가 변화 (달러 기준)" value={px} onChange={setPx} min={-50} max={100} step={5} unit="%" />
      <Knob label="지금 환율" value={fx1} onChange={setFx1} min={1000} max={1600} step={10} unit="원" />
      <div className="lp-split">
        <div><span>주가 몫</span><b className={tone(price)}>{price >= 0 ? "+" : ""}{wonCompact(price)}</b></div>
        <div><span>환율 몫</span><b className={tone(fx)}>{fx >= 0 ? "+" : ""}{wonCompact(fx)}</b></div>
        <div><span>원화 손익</span><b className={tone(total)}>{total >= 0 ? "+" : ""}{wonCompact(total)}</b></div>
      </div>
      <p className="hint">주가 몫 = (지금 달러 가치 - 산 달러) x 살 때 환율. 환율 몫 = 지금 달러 가치 x (지금 환율 - 살 때 환율). 둘을 더하면 원화 손익과 정확히 같음</p>
    </>
  );
}

export default function FxEffect() {
  const { d, error } = useHedge();
  return (
    <LearnPage
      id="fx-effect"
      one="미국 주식을 원화로 사면 수익이 두 갈래로 생김: 주가가 오른 몫, 그리고 그동안 달러가 비싸지거나 싸진 몫"
      figure={error ? <div className="error">{error}</div> : d ? <Bars d={d} /> : <div className="skel" style={{ height: 220 }} />}
      mine={<>
        <p>환율이 오르면(원화 약세) 주가가 그대로여도 원화 평가액이 늘고, 환율이 내리면 주가가 올라도 원화로는 덜 남을 수 있음</p>
        <p>내 해외 종목은 <Link to="/">한 장 요약</Link>의 보유 종목 표에서 평가손익 옆 '그중 환율 효과'로 따로 보임</p>
      </>}
      example={<Split />}
      traps={[
        <><b>환율은 오르기만 하지 않음.</b> 위 막대처럼 기간에 따라 환율 몫이 더해지기도, 깎이기도 함. 지난 몇 년의 원화 약세가 앞으로도 이어진다는 보장 없음</>,
        <><b>환전할 때 비용.</b> 원화를 달러로, 다시 원화로 바꿀 때마다 증권사 환전 수수료(스프레드)가 붙음</>,
        <>세금은 원화 기준으로 계산. 해외 주식 양도소득세는 살 때와 팔 때 환율로 원화 손익을 구하므로, 주가가 그대로여도 환율 때문에 세금이 생길 수 있음</>,
      ]}
      sources={[{ name: "Yahoo Finance 시세 (개인 확인용)" }, { name: "한국은행 ECOS 매매기준율", url: "https://ecos.bok.or.kr" }]}
      asof={d?.asof ?? "오늘"}
    />
  );
}
