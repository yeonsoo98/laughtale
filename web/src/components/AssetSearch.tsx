import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../lib/api";
import { PRESETS, type Preset } from "../lib/presets";

type Instrument = { symbol: string; name: string; asset_class: string; market: string; currency: string; provider: string };

const CLASS_KO: Record<string, string> = {
  equity: "주식", etf: "ETF", crypto: "코인", bond: "채권", gold: "금", commodity: "원자재", fx: "환율", other: "지수, 기타",
};
const WHERE: Record<string, string> = { krx: "국내", yahoo: "해외", upbit: "업비트" };
export const keyOf = (p: { provider: string; symbol: string }) => `${p.provider}:${p.symbol}`;

/** 종목 고르기 한 칸: 비어 있으면 관심 종목과 기본 목록, 입력하면 이름, 코드로 검색 (한글 가능).
 *  value 가 있으면 고른 종목 이름이 입력칸에 보이고, 누르면 다시 검색. */
export function AssetSearch({ value, onPick, quick = [], placeholder = "종목 이름이나 코드 (예: 엔비디아, 삼성전자, 비트코인)", width = 320, clearOnPick = false }: {
  value?: Preset | null; onPick: (p: Preset) => void; quick?: Preset[]; placeholder?: string; width?: number; clearOnPick?: boolean;
}) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [hits, setHits] = useState<Preset[]>([]);
  const [busy, setBusy] = useState(false);
  const [cursor, setCursor] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const seq = useRef(0);

  useEffect(() => {
    const term = q.trim();
    if (!term) { setHits([]); return; }
    const my = ++seq.current;
    setBusy(true);
    const t = setTimeout(() => {
      api<Instrument[]>(`/assets/search?q=${encodeURIComponent(term)}`)
        .then((r) => { if (my === seq.current) setHits(r.map((i) => ({ label: i.name || i.symbol, provider: i.provider, symbol: i.symbol, group: CLASS_KO[i.asset_class] ?? "기타", asset_class: i.asset_class, currency: i.currency }))); })
        .catch(() => { if (my === seq.current) setHits([]); })
        .finally(() => { if (my === seq.current) setBusy(false); });
    }, 300);
    return () => clearTimeout(t);
  }, [q]);

  useEffect(() => {  // 바깥을 누르면 닫기
    const h = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);

  const list = useMemo(() => {
    if (q.trim()) return hits;
    const seen = new Set<string>();
    return [...quick, ...PRESETS].filter((p) => (seen.has(keyOf(p)) ? false : (seen.add(keyOf(p)), true)));
  }, [q, hits, quick]);
  useEffect(() => setCursor(0), [list]);

  const pick = (p: Preset) => { onPick(p); setOpen(false); setQ(clearOnPick ? "" : ""); };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { setOpen(true); setCursor((c) => Math.min(c + 1, list.length - 1)); e.preventDefault(); }
    else if (e.key === "ArrowUp") { setCursor((c) => Math.max(c - 1, 0)); e.preventDefault(); }
    else if (e.key === "Enter" && open && list[cursor]) { pick(list[cursor]); e.preventDefault(); }
    else if (e.key === "Escape") setOpen(false);
  };
  const groups = [...new Set(list.map((p) => p.group))];

  return (
    <div className="asset-search-box" ref={box} style={{ width }}>
      <input
        value={open ? q : (value && !clearOnPick ? value.label : q)}
        placeholder={value && !clearOnPick ? value.label : placeholder}
        onFocus={() => { setOpen(true); setQ(""); }}
        onChange={(e) => { setQ(e.target.value); setOpen(true); }}
        onKeyDown={onKey}
      />
      {open && (
        <div className="asb-drop">
          {busy && <div className="asb-note">검색 중</div>}
          {!busy && q.trim() && !list.length && <div className="asb-note">결과 없음. 미국은 영문 이름이나 티커(PLTR), 국내는 이름이나 6자리 코드로</div>}
          {groups.map((g) => (
            <div key={g}>
              <div className="asb-group">{g}</div>
              {list.filter((p) => p.group === g).map((p) => {
                const i = list.indexOf(p);
                return (
                  <div key={keyOf(p)} className={`asb-item${i === cursor ? " on" : ""}`} onMouseEnter={() => setCursor(i)} onMouseDown={(e) => { e.preventDefault(); pick(p); }}>
                    <span>{p.label}</span><span className="muted">{p.symbol} {WHERE[p.provider] ?? ""}</span>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
