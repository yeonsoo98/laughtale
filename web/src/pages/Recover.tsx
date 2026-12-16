import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { LogoMark } from "../components/Icon";

const msg = (e: unknown) => (e instanceof Error ? e.message : "처리 실패");

/** 메일 속 주소의 # 뒤 토큰. 읽고 나면 주소창에서 지움 */
function useHashToken() {
  const [token] = useState(() => window.location.hash.slice(1));
  useEffect(() => { if (window.location.hash) window.history.replaceState(null, "", window.location.pathname); }, []);
  return token;
}

export function Forgot() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try { await api("/auth/password/forgot", { method: "POST", json: { email } }); setSent(true); }
    catch (err) { setError(msg(err)); } finally { setBusy(false); }
  };
  return (
    <div className="login-wrap">
      <Link to="/intro" className="logo"><LogoMark size={32} />laughtale</Link>
      <form className="login-card" onSubmit={submit}>
        <h1>비밀번호 찾기</h1>
        {sent ? <p className="ok">확인된 이메일이면 재설정 주소와 아이디를 발송. 30분 안에 열기</p> : (
          <>
            <label>가입한 이메일<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" autoFocus required /></label>
            {error && <div className="error">{error}</div>}
            <button disabled={busy}>{busy ? "요청 중" : "재설정 메일 받기"}</button>
          </>
        )}
        <p className="muted center-text"><Link to="/login">로그인으로</Link></p>
      </form>
    </div>
  );
}

export function Reset() {
  const token = useHashToken();
  const { setUser } = useAuth();
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState(token ? "" : "링크에 필요한 값이 없음, 메일의 주소를 그대로 열기");
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api("/auth/password/reset", { method: "POST", json: { token, password } });
      setUser(null);  // 재설정하면 기존 로그인은 모두 풀림
      setDone(true);
    } catch (err) { setError(msg(err)); } finally { setBusy(false); }
  };
  return (
    <div className="login-wrap">
      <Link to="/intro" className="logo"><LogoMark size={32} />laughtale</Link>
      <form className="login-card" onSubmit={submit}>
        <h1>새 비밀번호</h1>
        {done ? <p className="ok">변경 완료. 새 비밀번호로 로그인</p> : (
          <>
            <label>새 비밀번호 (8자 이상)<input type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" autoFocus required /></label>
            {error && <div className="error">{error}</div>}
            <button disabled={busy || !token}>{busy ? "변경 중" : "비밀번호 변경"}</button>
          </>
        )}
        <p className="muted center-text"><Link to={done ? "/login" : "/forgot"}>{done ? "로그인" : "메일 다시 받기"}</Link></p>
      </form>
    </div>
  );
}

export function Verify() {
  const token = useHashToken();
  const { refresh } = useAuth();
  const [state, setState] = useState<"wait" | "ok" | string>("wait");
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;  // 개발 모드의 두 번 실행 방지
    started.current = true;
    api("/auth/verify", { method: "POST", json: { token } })
      .then(() => { setState("ok"); return refresh(); })
      .catch((e) => setState(msg(e)));
  }, [token, refresh]);
  return (
    <div className="login-wrap">
      <Link to="/intro" className="logo"><LogoMark size={32} />laughtale</Link>
      <div className="login-card">
        <h1>이메일 확인</h1>
        {state === "wait" ? <p className="muted">확인 중</p> : state === "ok" ? <p className="ok">이메일 확인 완료</p> : <div className="error">{state}</div>}
        <p className="muted center-text"><Link to="/">laughtale 열기</Link></p>
      </div>
    </div>
  );
}
