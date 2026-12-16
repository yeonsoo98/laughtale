import { Component, useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../lib/api";

/** 화면 하나가 깨져도 메뉴는 남고, 다시 시도할 수 있게 */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(e: unknown) { console.error(e); }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="error">
        이 화면을 그리는 중 문제 발생. 입력한 데이터는 그대로 있음 <button className="ghost small" onClick={() => window.location.reload()}>새로고침</button>
      </div>
    );
  }
}

/** 화면에서 따로 처리하지 않은 요청 실패를 아래쪽에 알림 (조용히 실패하지 않게) */
export function FailureToast() {
  const [msg, setMsg] = useState("");
  useEffect(() => {
    const h = (e: PromiseRejectionEvent) => {
      if (!(e.reason instanceof ApiError)) return;
      e.preventDefault();
      if (e.reason.status !== 401) setMsg(e.reason.message);
    };
    window.addEventListener("unhandledrejection", h);
    return () => window.removeEventListener("unhandledrejection", h);
  }, []);
  useEffect(() => {
    if (!msg) return;
    const t = setTimeout(() => setMsg(""), 6000);
    return () => clearTimeout(t);
  }, [msg]);
  return msg ? <div className="toast" role="alert">{msg} <button className="link" onClick={() => setMsg("")}>닫기</button></div> : null;
}
