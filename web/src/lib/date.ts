/** 이 기기의 날짜 (YYYY-MM-DD). toISOString 은 세계표준시라 한국 오전 9시 전에는 어제가 나옴 */
export function localDay(d: Date = new Date()): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function daysAgo(n: number): string {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return localDay(d);
}
