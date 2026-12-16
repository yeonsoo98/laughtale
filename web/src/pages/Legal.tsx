import { PublicPage } from "../components/PublicPage";

const DRAFT = "초안. 사업자 정보, 시행일, 환불 기준은 정식 공개 전에 확정하고 법률 검토 필요";

export function Terms() {
  return (
    <PublicPage>
      <h1>이용약관</h1>
      <p className="warn">{DRAFT}</p>
      <h3>1. 서비스 내용</h3>
      <p>이용자가 입력한 계좌, 거래를 정리하고 적립 계획, 세금, 적정주가를 계산해 보여 주는 도구. 주문, 자금 이체, 투자 일임 기능 없음</p>
      <h3>2. 투자 판단의 책임</h3>
      <p>특정 종목의 매수, 매도 권유가 아님. 돌려받을 세금은 어림값이며 실제 연말정산 결과와 다를 수 있음. 적정주가는 과거 배수와 이익 자료에 따른 계산값. 과거에 모았다면 얼마인지 보여 주는 결과는 미래 수익을 보장하지 않음</p>
      <h3>3. 자료의 정확성</h3>
      <p>시세, 재무, 환율은 외부 자료로 늦거나 틀릴 수 있음. 세금 계산은 참고용이며 신고 전 국세청 또는 세무 전문가 확인 필요</p>
      <h3>4. 계정</h3>
      <p>계정은 본인만 사용. 비밀번호 관리는 이용자 책임. 서비스 운영을 방해하거나 자료를 대량으로 수집해 재배포하는 행위 금지</p>
      <h3>5. 요금과 환불</h3>
      <p>현재 결제를 받지 않음. 유료 전환 시 요금, 결제일, 해지, 환불 기준을 이 조항에 명시하고 사전 안내</p>
      <h3>6. 탈퇴</h3>
      <p>내 계정 화면에서 언제든 탈퇴 가능. 탈퇴 시 데이터는 서비스에서 바로 삭제</p>
    </PublicPage>
  );
}

export function Privacy() {
  return (
    <PublicPage>
      <h1>개인정보 처리방침</h1>
      <p className="warn">{DRAFT}</p>
      <div className="table-wrap">
        <table className="stats wide">
          <thead><tr><th>항목</th><th>쓰는 곳</th><th>보관</th></tr></thead>
          <tbody>
            <tr><td className="wrap">아이디, 비밀번호 (복원할 수 없는 형태로 저장)</td><td className="wrap">로그인</td><td>탈퇴까지</td></tr>
            <tr><td className="wrap">이메일</td><td className="wrap">이메일 확인, 비밀번호 재설정</td><td>탈퇴까지</td></tr>
            <tr><td className="wrap">계좌 이름, 거래, 관심 종목, 투자 기록, 절세 입력값 (총급여 등), 적립 계획과 매달 넣은 금액</td><td className="wrap">자산 정리, 세금과 분석 계산</td><td>삭제 또는 탈퇴까지</td></tr>
            <tr><td className="wrap">접속 IP</td><td className="wrap">비밀번호 대입, 가입 남용 방지</td><td className="wrap">서버 메모리에 잠시, 접속 기록 보관 기간은 공개 전 확정</td></tr>
          </tbody>
        </table>
      </div>
      <h3>백업</h3>
      <p>장애에 대비한 백업에는 탈퇴한 계정의 데이터가 남아 있을 수 있으며, 오래된 백업부터 순서대로 삭제 (기본 최근 14개 보관)</p>
      <h3>외부 제공</h3>
      <p>이용자의 자산 정보를 외부에 판매하거나 제공하지 않음. 시세 조회 때 외부 자료 제공처에는 종목 코드만 전달. 메일 발송 업체는 공개 전 명시</p>
      <h3>이용자 권리</h3>
      <p>기록 화면에서 내보내기, 내 계정 화면에서 이메일 변경과 탈퇴 가능. 문의처는 공개 전 명시</p>
    </PublicPage>
  );
}
