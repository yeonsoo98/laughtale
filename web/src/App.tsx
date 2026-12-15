import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./lib/auth";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Market from "./pages/Market";
import Watch from "./pages/Watch";
import Backtest from "./pages/Backtest";
import Tax from "./pages/Tax";
import Portfolio from "./pages/Portfolio";
import Summary from "./pages/Summary";
import Records from "./pages/Records";
import Valuation from "./pages/Valuation";
import Forecast from "./pages/Forecast";
import Leaders from "./pages/Leaders";

const NAV: { group: string; items: { to: string; label: string }[] }[] = [
  { group: "내 자산", items: [{ to: "/", label: "한눈에 보기" }, { to: "/portfolio", label: "계좌, 거래" }, { to: "/tax", label: "절세" }, { to: "/records", label: "기록" }] },
  { group: "시장", items: [{ to: "/watch", label: "관심 종목" }, { to: "/market", label: "시세 차트" }] },
  { group: "분석", items: [{ to: "/backtest", label: "백테스트" }, { to: "/valuation", label: "가치평가" }, { to: "/leaders", label: "주도주" }, { to: "/forecast", label: "예측 검증" }] },
];

function Layout() {
  const { user, loading, logout } = useAuth();
  if (loading) return <div className="center muted">확인 중</div>;
  if (!user) return <Navigate to="/login" replace />;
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
          <span>{user.username}</span>
          <button className="link" onClick={logout}>로그아웃</button>
        </div>
      </aside>
      <main><Outlet /></main>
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
            <Route path="/leaders" element={<Leaders />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
