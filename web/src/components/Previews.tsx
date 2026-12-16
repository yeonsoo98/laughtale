/** 소개 화면용 제품 미리보기. 실제 화면과 같은 부품, 숫자는 모두 예시 */
import { MonthCard, type MonthBucket, type PlanState } from "./MonthCard";
import { DEFAULT_PLAN, type PlanResult } from "./PlanCalc";

const BUCKETS_NOW: MonthBucket[] = [
  { key: "pension_savings", goal: 500_000, done: 500_000, marked: 500_000 }, { key: "isa", goal: 300_000, done: 300_000, marked: 300_000 },
  { key: "irp", goal: 0, done: 0, marked: 0 }, { key: "general", goal: 200_000, done: 0, marked: 0 },
];
const SAMPLE: PlanState = {
  plan: DEFAULT_PLAN, salary: null, result: { refund_now: 907_500, refund_year: 990_000, paid_year: 5_500_000 } as PlanResult,
  progress: {
    month: "2026-12", streak: 7, goal: 1_000_000, done: 800_000,
    buckets: BUCKETS_NOW,
    history: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((m) => ({ month: `2026-${String(m).padStart(2, "0")}`, amount: m === 12 ? 800_000 : m === 4 || m === 5 ? 0 : 1_000_000, buckets: BUCKETS_NOW })),
  },
};
const Sample = () => <span className="pv-tag">예시 화면</span>;

export const MonthPreview = () => <div className="pv-card" inert><Sample /><MonthCard s={SAMPLE} /></div>;

export function FairPreview() {
  return (
    <div className="pv-card" role="img" aria-label="적정주가 확인 화면 예시. 숫자는 예시"><Sample />
      <div className="card ez">
        <h3 className="ez-title">평소 수준</h3>
        <p className="ez-say">지금 가격은 이 회사가 1년에 버는 돈의 <b>24배</b>. 지난 10년은 대체로 18~31배에 거래됨</p>
        <div className="ez-range"><span className="ez-now" style={{ left: "46%" }}>지금 $182</span><i className="track" /><i className="band" style={{ left: "18%", width: "64%" }} /><i className="dot" style={{ left: "46%" }} /></div>
        <div className="ez-cells"><div><span>이보다 낮으면 싼 편</span><b>$137</b></div><div><span>평소 가운데</span><b>$190</b></div><div><span>이보다 높으면 비싼 편</span><b>$235</b></div></div>
      </div>
    </div>
  );
}
