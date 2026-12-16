const PATHS = {
  home: "M4 10.5 12 4l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z",
  wallet: "M4 7.5A2.5 2.5 0 0 1 6.5 5H17v3M4 7.5V17a2.5 2.5 0 0 0 2.5 2.5H20V8H6.5M16 13.8h.01",
  receipt: "M6 4h12v16l-3-1.8-3 1.8-3-1.8L6 20zM9.5 9h5M9.5 13h5",
  note: "M5 19.5V16L15.5 5.5l3.5 3.5L8.5 19.5zM13 8l3.5 3.5",
  star: "m12 4.5 2.3 4.8 5.2.7-3.8 3.6.9 5.2L12 16.3l-4.6 2.5.9-5.2L4.500 10l5.2-.7z",
  chart: "M4 19.5h16M4.500 15l4.500-5 4 3.500 6-7.500",
  scale: "M12 4.500v15M7.500 19.500h9M5 7.500h14M5 7.500l-2 6h4.500zM19 7.500l-2.500 6H21z",
  target: "M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16M12 15.500a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7",
  book: "M12 6.5C10 5 7 4.500 4 4.500v13.500c3 0 6 .5 8 2 2-1.500 5-2 8-2V4.500c-3 0-6 .5-8 2M12 6.500V20",
  candle: "M7 4v3M7 15v4M5 7h4v8H5zM17 5v4M17 16v3M15 9h4v7h-4z",
  menu: "M4.500 7h15M4.500 12h15M4.500 17h15",
  close: "m6 6 12 12M18 6 6 18",
  check: "m5 12.500 4.500 4.500L19 7.500",
} as const;
export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>;
}

/** 로고: 올라가는 차트 선이자 웃는 입 모양 */
export function LogoMark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="9" fill="#0a6b4f" />
      <path d="M7 15.500c2.600 7.600 13.400 8.400 17.500-5.500" fill="none" stroke="#fff" strokeWidth="3.200" strokeLinecap="round" />
      <circle cx="24.500" cy="9.800" r="2.700" fill="#8fe0bf" />
    </svg>
  );
}

/** 종목 이름 앞 글자. 한글은 한 자, 영문은 두 자 */
export function Mono({ name }: { name: string }) {
  const n = name.trim();
  return <span className="mono" aria-hidden="true">{/^[A-Za-z0-9]/.test(n) ? n.slice(0, 2).toUpperCase() : n.slice(0, 1)}</span>;
}
