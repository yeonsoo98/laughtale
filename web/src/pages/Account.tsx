import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type Me } from "../lib/api";
import { useAuth } from "../lib/auth";

const msg = (e: unknown) => (e instanceof Error ? e.message : "처리 실패");

/** 한 구역의 처리 상태 (진행 중, 결과, 오류) */
function useAction() {
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState("");
  const [error, setError] = useState("");
  const run = async (fn: () => Promise<string>) => {
    setBusy(true); setOk(""); setError("");
    try { setOk(await fn()); } catch (e) { setError(msg(e)); } finally { setBusy(false); }
  };
  const view = <>{ok && <p className="ok">{ok}</p>}{error && <div className="error">{error}</div>}</>;
  return { busy, run, view };
}

function EmailSection({ user, setUser }: { user: Me; setUser: (u: Me) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const act = useAction();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    act.run(async () => {
      setUser(await api<Me>("/auth/email", { method: "POST", json: { email, password } }));
      setEmail(""); setPassword("");
      return "확인 메일 발송 요청 완료. 메일 속 주소를 열면 등록 끝";
    });
  };
  return (
    <section className="block">
      <h3>이메일</h3>
      <p>{user.email ?? "등록 안 됨"} <span className={`badge ${user.email_verified ? "ok-b" : ""}`}>{user.email_verified ? "확인됨" : "확인 전"}</span></p>
      {!user.email_verified && <p className="muted">확인된 이메일이 있어야 비밀번호를 잊었을 때 재설정 가능</p>}
      {user.email && !user.email_verified && (
        <p><button className="ghost" disabled={act.busy} onClick={() => act.run(async () => {
          await api("/auth/verify/resend", { method: "POST" });
          return "확인 메일 다시 요청";
        })}>확인 메일 다시 받기</button></p>
      )}
      <form className="account-form" onSubmit={submit}>
        <label>새 이메일<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required /></label>
        <label>현재 비밀번호<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required /></label>
        <button disabled={act.busy}>{user.email ? "이메일 변경" : "이메일 등록"}</button>
      </form>
      {act.view}
    </section>
  );
}

function PasswordSection({ user, setUser }: { user: Me; setUser: (u: Me) => void }) {
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const act = useAction();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    act.run(async () => {
      setUser(await api<Me>("/auth/password", { method: "POST", json: { current, password } }));
      setCurrent(""); setPassword("");
      return "비밀번호 변경 완료, 다른 기기는 로그아웃";
    });
  };
  return (
    <section className="block">
      <h3>비밀번호</h3>
      <form className="account-form" onSubmit={submit}>
        <input type="text" value={user.username} autoComplete="username" readOnly hidden />
        <label>현재 비밀번호<input type="password" value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" required /></label>
        <label>새 비밀번호 (8자 이상)<input type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" required /></label>
        <button disabled={act.busy}>비밀번호 변경</button>
      </form>
      {act.view}
    </section>
  );
}

function DeleteSection({ clear }: { clear: () => void }) {
  const [password, setPassword] = useState("");
  const act = useAction();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!confirm("계좌, 거래, 기록, 관심 종목을 모두 삭제하고 탈퇴. 되돌릴 수 없음")) return;
    act.run(async () => {
      await api("/auth/delete", { method: "POST", json: { password } });
      clear();
      return "";
    });
  };
  return (
    <details className="block">
      <summary>탈퇴</summary>
      <p className="muted">모든 데이터가 바로 삭제됨. 필요하면 먼저 <Link to="/records">기록</Link> 에서 내보내기</p>
      <form className="account-form" onSubmit={submit}>
        <label>현재 비밀번호<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required /></label>
        <button className="ghost" disabled={act.busy}>데이터 삭제하고 탈퇴</button>
      </form>
      {act.view}
    </details>
  );
}

export default function Account() {
  const { user, setUser } = useAuth();
  if (!user) return null;
  const plan = user.is_admin ? "관리자 (모든 기능)" : user.pro
    ? `유료${user.plan_until ? `, ${new Date(user.plan_until).toLocaleDateString("ko-KR")}까지` : ""}` : "무료";
  return (
    <>
      <h2>내 계정</h2>
      <table className="form-table"><tbody>
        <tr><th>아이디</th><td>{user.username}</td></tr>
        <tr><th>이용권</th><td>{plan} <Link to="/intro">요금 보기</Link></td></tr>
      </tbody></table>
      <EmailSection user={user} setUser={setUser} />
      <PasswordSection user={user} setUser={setUser} />
      {!user.is_admin && <DeleteSection clear={() => setUser(null)} />}
    </>
  );
}
