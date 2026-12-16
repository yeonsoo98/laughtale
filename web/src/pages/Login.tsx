import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { LogoMark } from "../components/Icon";

export default function Login() {
  const { user, login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [allowSignup, setAllowSignup] = useState(false);

  useEffect(() => {
    api<{ allow_signup: boolean }>("/auth/config").then((c) => setAllowSignup(c.allow_signup)).catch(() => {});
  }, []);

  const from = (useLocation().state as { from?: string } | null)?.from;
  if (user) return <Navigate to={from ?? "/"} replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(username, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "로그인 실패");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-wrap">
      <Link to="/intro" className="logo"><LogoMark size={32} />laughtale</Link>
      <form className="login-card" onSubmit={submit}>
        <h1>로그인</h1>
        <label>아이디
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus />
        </label>
        <label>비밀번호
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
        </label>
        {from && !error && <p className="muted">로그인 후 보던 화면으로 이동</p>}
        {error && <div className="error">{error}</div>}
        <button disabled={busy || !username || !password}>{busy ? "확인 중" : "로그인"}</button>
        <p className="muted center-text"><Link to="/forgot">비밀번호 찾기</Link></p>
        {allowSignup && <p className="muted center-text">계정이 없으면 <Link to="/signup">가입</Link></p>}
      </form>
    </div>
  );
}
