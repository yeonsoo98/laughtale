import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./lib/auth";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Intro from "./pages/Intro";
import { Forgot, Reset, Verify } from "./pages/Recover";
import { Privacy, Terms } from "./pages/Legal";
import { LegalFooter } from "./components/PublicPage";
import { ErrorBoundary, FailureToast } from "./components/Guard";

// 화면은 열 때 받음 (첫 화면을 빠르게)
const Market = lazy(() => import("./pages/Market"));
const Watch = lazy(() => import("./pages/Watch"));
const Backtest = lazy(() => import("./pages/Backtest"));
const Tax = lazy(() => import("./pages/Tax"));
const Portfolio = lazy(() => import("./pages/Portfolio"));
const Summary = lazy(() => import("./pages/Summary"));
const Records = lazy(() => import("./pages/Records"));
const Valuation = lazy(() => import("./pages/Valuation"));
const Forecast = lazy(() => import("./pages/Forecast"));
const Leaders = lazy(() => import("./pages/Leaders"));
const Account = lazy(() => import("./pages/Account"));
const Try = lazy(() => import("./pages/Try"));

const NAV: { group: string; items: { to: string; label: string }[] }[] = [
  { group: "내 자산", items: [{ to: "/", label: "한눈에 보기" }, { to: "/portfolio", label: "계좌, 거래" }, { to: "/tax", label: "절세" }, { to: "/records", label: "기록" }] },
  { group: "시장", items: [{ to: "/watch", label: "관심 종목" }, { to: "/market", label: "시세 차트" }] },
  { group: "분석", items: [{ to: "/backtest", label: "백테스트" }, { to: "/valuation", label: "가치평가" }, { to: "/leaders", label: "주도주" }, { to: "/forecast", label: "예측 검증" }] },
];

function Layout() {
  const { user, loading, logout } = useAuth();
  const { pathname } = useLocation();
  if (loading) return <div className="center muted">확인 중</div>;
  if (!user) return <Navigate to={pathname === "/" ? "/intro" : "/login"} state={pathname === "/" ? undefined : { from: pathname }} replace />;
  return (
    <div className="shell">
      <aside>
        <div className="brand">laughtale</div>
        <nav>{NAV.map((g) => (
          <div key={g.group} className="nav-group">
            <div className="nav-title">{g.group}</div>
            {g.items.map((n) => <NavLink key={n.to} to={n.to} end>{n.label}</NavLink>)}
          </div>
        ))}</nav>
        <div className="user">
          <NavLink to="/account" title="내 계정">{user.username}</NavLink>
          <button className="link" onClick={logout}>로그아웃</button>
        </div>
      </aside>
      <main><ErrorBoundary key={pathname}><Suspense fallback={<p className="muted">불러오는 중</p>}><Outlet /></Suspense></ErrorBoundary><LegalFooter /></main>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/try" element={<ErrorBoundary><Suspense fallback={<div className="center muted">불러오는 중</div>}><Try /></Suspense></ErrorBoundary>} />
          <Route path="/intro" element={<Intro />} />
          <Route path="/forgot" element={<Forgot />} />
          <Route path="/reset" element={<Reset />} />
          <Route path="/verify" element={<Verify />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route element={<Layout />}>
            <Route path="/" element={<Summary />} />
            <Route path="/market" element={<Market />} />
          <Route path="/watch" element={<Watch />} />
            <Route path="/records" element={<Records />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/backtest" element={<Backtest />} />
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
