import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { LogoMark } from "./Icon";

export function LegalFooter() {
  return (
    <footer className="legal-foot">
      <p>투자 권유나 자문이 아닌 계산, 기록 도구. 시세와 재무 자료는 늦거나 틀릴 수 있으며 투자 판단과 결과는 이용자 책임</p>
      <p><Link to="/intro">소개, 요금</Link><Link to="/terms">이용약관</Link><Link to="/privacy">개인정보 처리방침</Link><a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">차트: TradingView Lightweight Charts</a></p>
    </footer>
  );
}

export function PublicNav() {
  const { user } = useAuth();
  return (
    <header className="pub-nav">
      <div>
        <Link to={user ? "/" : "/intro"} className="logo"><LogoMark />laughtale</Link>
        <nav className="wide-only"><Link to="/learn">계좌 기준</Link><Link to="/try">매달 모았다면</Link><a href="/intro#price">요금</a></nav>
        <span className="pub-nav-end">
          {user ? <Link className="btn small" to="/">내 자산</Link> : <><Link to="/login">로그인</Link><Link className="btn small wide-only" to="/signup">시작하기</Link></>}
        </span>
      </div>
    </header>
  );
}

/** 로그인 없이 보는 화면의 틀 */
export function PublicPage({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  return (
    <>
      <PublicNav />
      <div className={wide ? "public wide" : "public"}>
        <div className="public-body">{children}</div>
        <LegalFooter />
      </div>
    </>
  );
}
