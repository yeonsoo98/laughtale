import type { Plans } from "../lib/api";
import { bandName, bandOf, pct, useBoard } from "../lib/board";
import { wonCompact } from "../poneglyph/format";
import { Icon } from "./Icon";

const won = (v: number) => `${v.toLocaleString("ko-KR")}원`;

/** 무료와 유료의 경계를 한 표로, 그 아래에 요금과 환급액 크기 비교 */
export function PlanTable({ plans, salary }: { plans: Plans; salary: number }) {
  const { board } = useBoard();
  const groups = [...new Set(plans.features.map((f) => f.group))];
  const b = board && board.bands[bandOf(board.bands, salary || 35_000_000)];
  const need = b && plans.yearly / b.rate; // 1년 요금만큼 돌려받는 납입액
  return (
    <>
      <div className="pt">
        <table>
          <thead><tr>
            <td><span className="sr">기능</span></td>
            <th scope="col">무료<b>0원</b><small>알아보고 계획까지</small></th>
            <th scope="col" className="pro">유료<b>월 {won(plans.monthly)}</b><small>매달 지키고 챙기기</small></th>
          </tr></thead>
          {groups.map((g) => (
            <tbody key={g}>
              <tr className="pt-group"><th colSpan={2} scope="rowgroup">{g}</th><td className="pro" /></tr>
              {plans.features.filter((f) => f.group === g).map((f) => (
                <tr key={f.key}><th scope="row">{f.label}<small>{f.detail}</small></th>
                  <td>{f.pro ? <span className="pt-no"><span className="sr">미포함</span></span> : <Yes />}</td><td className="pro"><Yes /></td></tr>
              ))}
            </tbody>
          ))}
          <tfoot><tr><td /><td>가입만 하면 사용</td><td className="pro">연 {won(plans.yearly)}<small>{won(plans.monthly * 12 - plans.yearly)} 절약</small></td></tr></tfoot>
        </table>
      </div>
      {b && need && (
        <div className="pt-worth">
          <h3>1년 요금과 1년 환급액</h3>
          <p>연봉 {bandName(b)}원 기준</p>
          <dl>
            <div><dt>유료 1년 요금</dt><dd><i className="fee" style={{ width: `${(plans.yearly / b.refund) * 100}%` }} /><b>{won(plans.yearly)}</b></dd></div>
            <div><dt>연금 계좌로 받을 수 있는 환급</dt><dd><i style={{ width: "100%" }} /><b>약 {wonCompact(b.refund)}</b></dd></div>
          </dl>
          <p className="muted">연금저축에 1년 동안 {wonCompact(need)}(월 {wonCompact(need / 12)})을 넣으면 돌려받는 세금이 요금과 같음 (환급 {pct(b.rate)}). 환급은 laughtale 없이도 받을 수 있는 돈이고, laughtale은 얼마까지 넣을지와 매달 넣었는지를 챙기는 역할</p>
        </div>
      )}
    </>
  );
}
const Yes = () => <span className="pt-yes"><Icon name="check" /><span className="sr">포함</span></span>;
