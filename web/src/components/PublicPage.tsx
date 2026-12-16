import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export function LegalFooter() {
  return (
    <footer className="legal-foot">
      <p>투자 권유나 자문이 아닌 계산, 기록 도구. 시세와 재무 자료는 늦거나 틀릴 수 있으며 투자 판단과 결과는 이용자 책임</p>
      <p><Link to="/intro">소개, 요금</Link><Link to="/terms">이용약관</Link><Link to="/privacy">개인정보 처리방침</Link></p>
    </footer>
  );
}

/** 로그인 없이 보는 화면의 틀 */
export function PublicPage({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  return (
    <div className={wide ? "public wide" : "public"}>
      <header className="row-between"><Link to="/" className="public-brand">laughtale</Link><Link to="/try">그때 샀다면</Link></header>
      <div className="public-body">{children}</div>
      <LegalFooter />
    </div>
  );
}
