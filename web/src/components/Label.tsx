import { help } from "../lib/glossary";

/** 입력표 머리 칸: 용어 풀이가 있으면 점선 밑줄 + 마우스 올리면 설명 */
export function Th({ children }: { children: string }) {
  const h = help(children);
  return <th className={h ? "has-help" : ""} title={h}>{children}</th>;
}
