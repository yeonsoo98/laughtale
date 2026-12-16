import { useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { LogoMark } from "../components/Icon";

const ID_RULE = /^[A-Za-z0-9_.-]{3,32}$/;

export default function Signup() {
  const { user, signup } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [email, setEmail] = useState("");
  const [agree, setAgree] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const idOk = ID_RULE.test(username);
  const pwOk = password.length >= 8;
  const same = password === confirm;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await signup({ username, password, email, agree_terms: agree });
    } catch (err) {
      setError(err instanceof Error ? err.message : "가입 실패");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-wrap">
      <Link to="/intro" className="logo"><LogoMark size={32} />laughtale</Link>
      <form className="login-card" onSubmit={submit}>
        <h1>가입</h1>
        <p className="muted">laughtale 계정 만들기</p>
        <label>아이디
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus />
          <span className={`hint ${username && !idOk ? "bad" : ""}`}>영문, 숫자, _ . - 로 3~32자</span>
        </label>
        <label>비밀번호
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
          <span className={`hint ${password && !pwOk ? "bad" : ""}`}>8자 이상</span>
        </label>
        <label>비밀번호 확인
          <input type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" />
          {confirm && !same && <span className="hint bad">비밀번호 불일치</span>}
        </label>
        <label>이메일
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
          <span className="hint">비밀번호를 잊었을 때 사용</span>
        </label>
        <label className="check">
          <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
          <span><Link to="/terms" target="_blank">이용약관</Link>, <Link to="/privacy" target="_blank">개인정보 처리방침</Link> 동의</span>
        </label>
        {error && <div className="error">{error}</div>}
        <button disabled={busy || !idOk || !pwOk || !same || !email || !agree}>{busy ? "가입 중" : "가입하고 시작"}</button>
        <p className="muted center-text">이미 계정이 있으면 <Link to="/login">로그인</Link></p>
      </form>
    </div>
  );
}
