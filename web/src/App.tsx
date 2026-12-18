import { lazy, Suspense, useEffect, useState } from "react";
import { BrowserRouter, Link, Navigate, NavLink, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./lib/auth";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Intro from "./pages/Intro";
import { Forgot, Reset, Verify } from "./pages/Recover";
import { Privacy, Terms } from "./pages/Legal";
import { Icon, LogoMark, type IconName } from "./components/Icon";
import { LegalFooter, PublicPage } from "./components/PublicPage";
import { ErrorBoundary, FailureToast } from "./components/Guard";

// 화면은 열 때 받음 (첫 화면을 빠르게)
const Market = lazy(() => import("./pages/Market"));
const Watch = lazy(() => import("./pages/Watch"));
const Tax = lazy(() => import("./pages/Tax"));
const Portfolio = lazy(() => import("./pages/Portfolio"));
const Summary = lazy(() => import("./pages/Summary"));
const Records = lazy(() => import("./pages/Records"));
const Valuation = lazy(() => import("./pages/Valuation"));
const Forecast = lazy(() => import("./pages/Forecast"));
const Leaders = lazy(() => import("./pages/Leaders"));
const Account = lazy(() => import("./pages/Account"));
const Plan = lazy(() => import("./pages/Plan"));
const Learn = lazy(() => import("./pages/Learn"));
const Try = lazy(() => import("./pages/Try"));
const LearnTopic = lazy(() => import("./pages/LearnTopic"));

type Item = { to: string; label: string; icon: IconName };
const NAV: { group: string; items: Item[] }[] = [
  { group: "모으기", items: [{ to: "/", label: "홈", icon: "home" }, { to: "/plan", label: "적립 계획", icon: "target" }, { to: "/portfolio", label: "계좌, 거래", icon: "wallet" }, { to: "/tax", label: "절세", icon: "receipt" }, { to: "/records", label: "기록", icon: "note" }] },
  { group: "알아보기", items: [{ to: "/learn", label: "배우기", icon: "book" }, { to: "/try", label: "매달 모았다면", icon: "chart" }, { to: "/valuation", label: "적정주가 확인", icon: "scale" }, { to: "/watch", label: "관심 종목", icon: "star" }, { to: "/market", label: "시세 차트", icon: "candle" }] },
];
// 휴대폰 아래쪽 메뉴
const TABS: Item[] = [{ to: "/", label: "홈", icon: "home" }, { to: "/plan", label: "계획", icon: "target" }, { to: "/portfolio", label: "거래", icon: "wallet" }, { to: "/learn", label: "배우기", icon: "book" }];

const Groups = () => <>{NAV.map((g) => (
  <div key={g.group} className="nav-group">
    <div className="nav-title">{g.group}</div>
    {g.items.map((n) => <NavLink key={n.to} to={n.to} end><Icon name={n.icon} />{n.label}</NavLink>)}
  </div>
))}</>;

export const PageSkeleton = () => (
  <div className="skel-page" role="status" aria-label="불러오는 중">
    <div className="skel" style={{ height: 34, width: 180 }} /><div className="skel" style={{ height: 220 }} /><div className="skel" style={{ height: 320 }} />
  </div>
);

function Layout() {
  const { user, loading, logout } = useAuth();
  const { pathname } = useLocation();
  const [menu, setMenu] = useState(false);
  useEffect(() => { setMenu(false); window.scrollTo(0, 0); }, [pathname]);
  if (loading) return <div className="center muted">확인 중</div>;
  if (!user) return <Navigate to={pathname === "/" ? "/intro" : "/login"} state={pathname === "/" ? undefined : { from: pathname }} replace />;
  const initial = user.username.slice(0, 1).toUpperCase();
  return (
    <div className="shell">
      <aside>
        <Link to="/" className="logo"><LogoMark />laughtale</Link>
        <nav aria-label="전체 메뉴"><Groups /></nav>
        <div className="user">
          <Link to="/account" title="내 계정"><span className="avatar">{initial}</span>{user.username}</Link>
          <button className="link" onClick={logout}>로그아웃</button>
        </div>
      </aside>
      <div className="topbar"><Link to="/" className="logo"><LogoMark />laughtale</Link><Link to="/account" className="avatar" aria-label="내 계정">{initial}</Link></div>
      <main><ErrorBoundary key={pathname}><Suspense fallback={<PageSkeleton />}><Outlet /></Suspense></ErrorBoundary><LegalFooter /></main>
      <nav className="tabbar" aria-label="주요 메뉴">
        {TABS.map((t) => <NavLink key={t.to} to={t.to} end><Icon name={t.icon} size={23} />{t.label}</NavLink>)}
        <button type="button" onClick={() => setMenu(true)} aria-expanded={menu}><Icon name="menu" size={23} />전체</button>
      </nav>
      {menu && (
        <div className="sheet" role="dialog" aria-label="전체 메뉴">
          <div className="row-between"><h2>전체 메뉴</h2><button className="link" onClick={() => setMenu(false)} aria-label="닫기"><Icon name="close" size={26} /></button></div>
          <Groups />
          <div className="nav-group"><NavLink to="/account">내 계정</NavLink><a href="#logout" onClick={(e) => { e.preventDefault(); logout(); }}>로그아웃</a></div>
        </div>
      )}
    </div>
  );
}

/** 로그인 없이도 보는 화면. 로그인했으면 앱 틀 안에서 */
function Open() {
  const { user, loading } = useAuth();
  if (loading) return <div className="center muted">확인 중</div>;
  return user ? <Layout /> : <PublicPage wide><ErrorBoundary><Suspense fallback={<PageSkeleton />}><Outlet /></Suspense></ErrorBoundary></PublicPage>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/intro" element={<Intro />} />
          <Route path="/forgot" element={<Forgot />} />
          <Route path="/reset" element={<Reset />} />
          <Route path="/verify" element={<Verify />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route element={<Open />}>
            <Route path="/try" element={<Try />} />
            <Route path="/learn" element={<Learn />} />
            <Route path="/learn/:id" element={<LearnTopic />} />
          </Route>
          <Route element={<Layout />}>
            <Route path="/plan" element={<Plan />} />
            <Route path="/" element={<Summary />} />
            <Route path="/market" element={<Market />} />
          <Route path="/watch" element={<Watch />} />
            <Route path="/records" element={<Records />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/tax" element={<Tax />} />
            <Route path="/valuation" element={<Valuation />} />
            <Route path="/forecast" element={<Forecast />} />
            <Route path="/account" element={<Account />} />
            <Route path="/leaders" element={<Leaders />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      <FailureToast />
    </AuthProvider>
  );
}
