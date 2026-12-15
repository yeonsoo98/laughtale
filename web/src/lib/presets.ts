// 자산군별 기본 종목. 검색 기능이 붙기 전까지 화면에서 빠르게 고르는 용도
export type Preset = { label: string; provider: string; symbol: string; group: string; asset_class?: string; currency?: string };

export const PRESETS: Preset[] = [
  { group: "국내 주식", label: "삼성전자", provider: "krx", symbol: "005930" },
  { group: "국내 주식", label: "KODEX 200", provider: "krx", symbol: "069500" },
  { group: "미국 주식", label: "S&P500 (SPY)", provider: "yahoo", symbol: "SPY" },
  { group: "미국 주식", label: "나스닥100 (QQQ)", provider: "yahoo", symbol: "QQQ" },
  { group: "코인", label: "비트코인", provider: "upbit", symbol: "KRW-BTC" },
  { group: "코인", label: "이더리움", provider: "upbit", symbol: "KRW-ETH" },
  { group: "채권", label: "미 장기채 (TLT)", provider: "yahoo", symbol: "TLT" },
  { group: "채권", label: "미 단기채 (SHY)", provider: "yahoo", symbol: "SHY" },
  { group: "금", label: "금 선물 (GC=F)", provider: "yahoo", symbol: "GC=F" },
  { group: "금", label: "ACE KRX금현물", provider: "krx", symbol: "411060" },
  { group: "원자재", label: "WTI 원유 (CL=F)", provider: "yahoo", symbol: "CL=F" },
  { group: "원자재", label: "은 (SI=F)", provider: "yahoo", symbol: "SI=F" },
  { group: "원자재", label: "구리 (HG=F)", provider: "yahoo", symbol: "HG=F" },
  { group: "환율", label: "원/달러", provider: "yahoo", symbol: "KRW=X" },
];
