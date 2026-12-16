export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** 로그인이 만료되면 AuthProvider 가 듣고 로그인 화면으로 보냄 */
export const SESSION_EXPIRED = "lt:session-expired";

const FIELD_KO: Record<string, string> = {
  username: "아이디", password: "비밀번호", current: "현재 비밀번호", email: "이메일", name: "이름", symbol: "종목 코드",
  trade_date: "날짜", entry_date: "날짜", buy_date: "매수일", start: "시작일", quantity: "수량", price: "단가", amount: "금액",
  fee: "수수료", tax: "세금", fx_rate: "환율", memo: "메모", title: "제목", body: "내용", review_date: "다시 볼 날", keys: "종목",
  initial: "초기 금액", monthly: "월 적립", fee_pct: "거래 비용", benchmark: "비교 기준", birth_year: "출생 연도",
  gross_salary: "총급여", comprehensive_income: "종합소득금액", horizon: "예측 기간", step: "재학습 간격", threshold: "보유 기준 확률",
  discount_rate: "할인율", terminal_growth: "영구성장률", growth: "성장률", years: "기간", high_years: "고성장 기간", group: "묶음 이름",
};
type Issue = { loc?: (string | number)[]; msg?: string };

function issueText(i: Issue): string {
  const own = i.msg?.match(/^Value error, (.+)$/)?.[1];
  if (own) return own;
  const field = [...(i.loc ?? [])].reverse().find((x) => typeof x === "string" && x in FIELD_KO) as string | undefined;
  return field ? `${FIELD_KO[field]} 값 확인 필요` : "입력값 확인 필요";
}

function errorText(status: number, detail: unknown): string {
  if (typeof detail === "string" && status < 500) return detail;
  if (Array.isArray(detail)) return [...new Set((detail as Issue[]).map(issueText))].join(", ");
  if (typeof detail === "string" && /[가-힣]/.test(detail)) return detail;
  if (status === 502 || status === 503 || status === 504) return "서버 응답 없음, 잠시 후 다시 시도";
  return status >= 500 ? "서버에서 처리 중 문제 발생, 잠시 후 다시 시도" : "요청 처리 실패";
}

export async function api<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const { json, ...rest } = init ?? {};
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      credentials: "include",
      ...rest,
      headers: json !== undefined ? { "Content-Type": "application/json" } : rest.headers,
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
  } catch {
    throw new ApiError(0, "연결 실패, 인터넷 상태 확인 후 다시 시도");
  }
  if (!res.ok) {
    const detail = await res.json().then((b) => b.detail, () => undefined);
    if (res.status === 401 && !path.startsWith("/auth/")) window.dispatchEvent(new Event(SESSION_EXPIRED));
    throw new ApiError(res.status, errorText(res.status, detail));
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export type Bar = { date: string; open: number; high: number; low: number; close: number; volume: number };
export type Me = {
  id: number; username: string; is_admin: boolean;
  email: string | null; email_verified: boolean; pro: boolean; plan_until: string | null;
};
export type Plans = {
  monthly: number; yearly: number; enforced: boolean;
  features: { key: string; group: string; label: string; detail: string; pro: boolean }[];
};
