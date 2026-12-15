import { useEffect, useState } from "react";

/** 입력값을 브라우저에 기억 (다시 열어도 마지막 값). 형식이 바뀌면 기본값과 합침 */
export function usePersistentState<T>(key: string, initial: T): [T, (v: T | ((p: T) => T)) => void] {
  const [v, setV] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(`lt:${key}`);
      if (raw === null) return initial;
      const parsed = JSON.parse(raw);
      return initial && typeof initial === "object" && !Array.isArray(initial) ? { ...initial, ...parsed } : parsed;
    } catch { return initial; }
  });
  useEffect(() => { try { localStorage.setItem(`lt:${key}`, JSON.stringify(v)); } catch { /* 저장 공간 없음 */ } }, [key, v]);
  return [v, setV];
}
