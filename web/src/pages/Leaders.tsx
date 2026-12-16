import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useWatchAssets } from "../lib/watch";

type Info = { ready: boolean; message: string; scorers: { id: string; label: string }[] };

/** 주도주 찾기: 자리만. 알고리즘은 backend/src/laughtale/modules/leaders 에 Scorer 로 추가 */
export default function Leaders() {
  const [info, setInfo] = useState<Info | null>(null);
  const watch = useWatchAssets();
  useEffect(() => { api<Info>("/leaders").then(setInfo); }, []);
  return (
    <section>
      <h2>주도주</h2>
      <p className="muted">시장을 이끄는 종목 찾기. 기준(알고리즘)은 정한 뒤 넣을 예정</p>
      <p className="pg-empty">{info?.message ?? "확인 중"}</p>
      <table className="stats">
        <thead><tr><th>항목</th><th>내용</th></tr></thead>
        <tbody>
          <tr><td>후보 종목</td><td>관심 종목 {watch.length}개 (관심 종목 화면에서 관리)</td></tr>
          <tr><td>결과 형태</td><td>점수 높은 순 표 + 점수를 만든 근거별 값, 한 장 요약으로 기록 저장</td></tr>
          <tr><td>등록된 알고리즘</td><td>{info?.scorers.length ? info.scorers.map((s) => s.label).join(", ") : "없음"}</td></tr>
        </tbody>
      </table>
    </section>
  );
}
