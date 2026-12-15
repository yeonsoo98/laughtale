export default function Portfolio() {
  return (
    <section>
      <h2>포트폴리오</h2>
      <p className="muted">1단계에서 구현 예정</p>
      <table className="stats">
        <thead><tr><th>기능</th><th>내용</th></tr></thead>
        <tbody>
          <tr><td>계좌 등록</td><td>일반, ISA, IRP, 연금저축, 코인 거래소 구분</td></tr>
          <tr><td>거래 입력</td><td>직접 입력, CSV 업로드, 증권사 API 동기화 (토스, 한국투자)</td></tr>
          <tr><td>현황</td><td>평가액, 수익률, 자산군별 비중, 환율 반영 원화 환산</td></tr>
          <tr><td>리밸런싱</td><td>목표 비중 대비 매수/매도 제안 (절세 계좌 우선 배치)</td></tr>
        </tbody>
      </table>
    </section>
  );
}
